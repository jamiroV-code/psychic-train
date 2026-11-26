import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PerpWorkbench } from "../PerpWorkbench";
import * as api from "@/lib/api/perp";
import type { PerpModelsResponse, PerpSeriesResponse } from "@/lib/types/perp";
vi.mock("@/lib/api/perp",()=>({fetchPerpSeries:vi.fn(),fetchPerpModels:vi.fn(),fetchPerpHistory:vi.fn(),fetchPerpHandover:vi.fn(),fetchPerpMarkers:vi.fn(),confirmPerpModel:vi.fn(),rejectPerpModel:vi.fn(),approvePerpModel:vi.fn(),withdrawPerpModel:vi.fn()}));
vi.mock("@/lib/island-loader",()=>({loadIslands:vi.fn().mockRejectedValue(new Error("Chart bundle unavailable"))}));
const response=(symbol:"BTC"|"ETH",value:number):PerpSeriesResponse=>({symbol,server_time:"2026-11-20",closed_through:"2026-11-19",history_from:null,display_only:symbol==="ETH",grid_dates:["2026-11-19"],series:[{id:"price",venue:"CCXT",label:"Price",unit:"USD",derived:false,display_only:symbol==="ETH",status:"ok",reason:null,source:"cache",as_of_utc:null,last_closed_date:"2026-11-19",staleness_limit_days:2,backfill_from:null,forward_from:null,points:[{date:"2026-11-19",value,missing:false,reason:null,gap_before:false,as_of_utc:null,origin:"cache",source:"cache",derived:false}]}]});
const models:PerpModelsResponse={history_status:"ok",torn_tail:0,models:[{id:"one",name:"One model",version:"1",module:"test",signal_range:["neutral"],inputs:[],suggestion:{reading:"neutral",data_day:"2026-11-19",reason:null},state:"pending",quiet_rejection:null,approved:false,approved_version:null,approved_older_version:false,last_confirmed:null}]};
afterEach(()=>{cleanup();vi.clearAllMocks();});
describe("Perp failure isolation and response races",()=>{
 it("keeps successful models and source values visible when local history fails",async()=>{
  vi.mocked(api.fetchPerpSeries).mockResolvedValue(response("BTC",123.456));vi.mocked(api.fetchPerpModels).mockResolvedValue(models);vi.mocked(api.fetchPerpHistory).mockRejectedValue(new Error("History cannot be read"));vi.mocked(api.fetchPerpHandover).mockResolvedValue({status:"no confirmed perp reading",entries:[]});
  render(<PerpWorkbench/>);
  expect(await screen.findByTestId("perp-model-card-one")).toHaveAttribute("data-state","error");expect(screen.getByTestId("perp-model-confirm")).toBeDisabled();
  await waitFor(()=>expect(screen.getByTestId("perp-readout")).toHaveAttribute("data-value","123.456"));
  expect(screen.getByText(/History cannot be read/)).toBeVisible();
 });
 it("does not let a late BTC response replace ETH and hides all model controls on ETH",async()=>{
  const { promise: btc, resolve: resolveBtc } = Promise.withResolvers<PerpSeriesResponse>();
  vi.mocked(api.fetchPerpSeries).mockImplementation(symbol=>symbol==="BTC"?btc:Promise.resolve(response("ETH",456)));
  vi.mocked(api.fetchPerpModels).mockResolvedValue(models);vi.mocked(api.fetchPerpHistory).mockResolvedValue([]);vi.mocked(api.fetchPerpHandover).mockResolvedValue({status:"no confirmed perp reading",entries:[]});
  render(<PerpWorkbench/>);fireEvent.click(screen.getByTestId("perp-symbol-ETH"));
  await waitFor(()=>expect(screen.getByTestId("perp-readout")).toHaveAttribute("data-value","456"));
  await act(async()=>{resolveBtc(response("BTC",999));await btc;});
  expect(screen.getByTestId("perp-readout")).toHaveAttribute("data-value","456");expect(screen.queryByTestId("perp-model-card-one")).toBeNull();expect(screen.queryByTestId("perp-model-confirm")).toBeNull();
 });
});
