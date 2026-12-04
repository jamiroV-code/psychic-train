import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { ModelCards, PaneReadout, PerpNotes, SeriesPicker } from "../PerpWorkbench";
import { actionAllowed, readoutIndex, NO_CLAIM_DATA_LABELS, seriesKey } from "@/lib/perp-view-model";
import type { PerpModel, PerpSeries } from "@/lib/types/perp";
const model: PerpModel = { id:"test", name:"Test model", version:"2", module:"test", signal_range:["neutral"], inputs:[{venue:"Binance",series_id:"long_short_accounts",value:1.2,date:"2026-11-19",as_of_utc:"2026-11-20T00:00:00Z"}], suggestion:{reading:"neutral",data_day:"2026-11-19",reason:null},state:"pending",quiet_rejection:null,approved:false,approved_version:null,approved_older_version:false,last_confirmed:null };
const series: PerpSeries = {id:"long_short_accounts",venue:"Binance",label:"Long/short account ratio",unit:"ratio",derived:false,display_only:false,status:"stale",reason:null,source:"stored daily",as_of_utc:"2026-11-20T00:00:00Z",last_closed_date:"2026-11-19",staleness_limit_days:2,backfill_from:"2024-01-01",forward_from:"2026-01-01",points:[{date:"2026-11-19",value:null,missing:true,reason:"input-gap",gap_before:false,as_of_utc:null,origin:null,source:null,derived:false}]};
describe("Perp consumer behavior",()=>{
 it.each(["error","insufficient","confirmed","rejected-quiet","pending"] as const)("exposes %s and only pending decision controls",state=>{ const view=render(<ModelCards models={[{...model,state}]} safe busy={false} onAction={vi.fn()} labels={new Map()} />); expect(screen.getByTestId("perp-model-card-test")).toHaveAttribute("data-state",state); expect(screen.queryByTestId("perp-model-confirm")!==null).toBe(state==="pending"); view.unmount(); });
 it("does not disclose a previous reading when canonical history is unreadable",()=>{render(<ModelCards models={[{...model,last_confirmed:{reading:"previous-private-reading",data_day:"2026-11-19",confirmed_at_utc:"2026-11-20T00:00:00Z",model_version:"1",older_version:true}}]} safe={false} busy={false} onAction={vi.fn()} labels={new Map()} />);expect(screen.getByTestId("perp-model-card-test")).toHaveAttribute("data-state","error");expect(screen.getByTestId("perp-model-confirm")).toBeDisabled();expect(screen.getByTestId("perp-model-approve")).toBeDisabled();expect(screen.queryByText(/previous-private-reading/)).toBeNull();});
 it("never turns a missing observation into zero",()=>{render(<PaneReadout series={series} date="2026-11-19" index={0}/>);const cell=screen.getByTestId("perp-readout");expect(cell).not.toHaveAttribute("data-value");expect(cell).toHaveTextContent("no data");expect(cell).toHaveTextContent("stale");});
 it("bounds hover indices, including empty grids",()=>{expect(readoutIndex(2,99)).toBe(1);expect(readoutIndex(2,-1)).toBe(1);expect(readoutIndex(0,null)).toBe(-1);expect(readoutIndex(2,0)).toBe(0);});
 it("refuses actions without canonical history, on busy cards, or without a valid suggestion",()=>{expect(actionAllowed(model,"confirm",true,false)).toBe(true);expect(actionAllowed(model,"confirm",false,false)).toBe(false);expect(actionAllowed(model,"approve",true,true)).toBe(false);expect(actionAllowed({...model,suggestion:{...model.suggestion,reading:null}},"reject",true,false)).toBe(false);expect(actionAllowed({...model,state:"confirmed"},"reject",true,false)).toBe(false);});
 it("applies the exact data-label exemption and catches a planted model reading",()=>{
  const banned=/\b(confidence|probabilit(y|ies)|edge|short(s|ing)?|leverage|\d+x|target|stop(-loss)?)\b/i;
  const clean=(text:string)=>NO_CLAIM_DATA_LABELS.reduce((s,label)=>s.split(label).join(""),text);
  expect(banned.test(clean("Long/short account ratio edge"))).toBe(true);
  expect(banned.test(clean("Long/short account ratio"))).toBe(false);
  const labels=new Map([[seriesKey(series),series.label]]);
  const view=render(<>
   <PerpNotes/>
   <SeriesPicker series={[series]} selected={[]} onAdd={vi.fn()}/>
   <PaneReadout series={series} date="2026-11-19" index={0}/>
   <ModelCards models={[model]} safe busy={false} onAction={vi.fn()} labels={labels}/>
  </>);
  expect(banned.test(clean(view.container.textContent??""))).toBe(false);
  expect(view.container).toHaveTextContent("Signals are indicators, not predictions.");
  view.rerender(<ModelCards models={[{...model,suggestion:{...model.suggestion,reading:"short"}}]} safe busy={false} onAction={vi.fn()} labels={labels}/>);
  expect(banned.test(clean(view.container.textContent??""))).toBe(true);
 });
});
