"""Offline descriptive research only: availability first, no tuning/calibration."""
import argparse
from collections import Counter
import json

import pandas as pd

from api.analytics.htf_evidence import score_history
from api.data.htf_store import load_dataset


def assess(dataset, start, end):
    rows = score_history(dataset,start,end)
    profiles = {}
    for profile in ('pre-ETF-14','full-16'):
        subset = [r for r in rows if r['profile'] == profile]
        available = [r for r in subset if r['status'] == 'ok']
        profiles[profile] = {'expected_days':len(subset),'available_days':len(available),
            'first_available':available[0]['data_day'] if available else None,
            'last_available':available[-1]['data_day'] if available else None,
            'unavailable_factor_days':dict(Counter(c['id'] for r in subset for c in r['components'] if c['status'] not in ('ok','not_applicable')))}
    prices = pd.Series(dataset.series.get('price').values,dtype=float).sort_index() if 'price' in dataset.series else pd.Series(dtype=float)
    summaries = {}
    # Unconditioned rank association, no selected-low labels, threshold fitting or
    # claims that retrospective/revised weights forecast unseen cycles.
    for horizon in (30,90,365):
        points = []
        for r in rows:
            if r['status'] != 'ok':
                continue
            day = pd.Timestamp(r['data_day'])
            dates = pd.date_range(day,day+pd.Timedelta(days=horizon),freq='D').strftime('%Y-%m-%d')
            window = prices.reindex(dates)
            if window.isna().any() or (window <= 0).any():
                continue
            points.append((r['profile'],r['score'],float(window.iloc[-1]/window.iloc[0]-1),float((window/window.cummax()-1).min())))
        all_points = pd.DataFrame(points,columns=['profile','score','forward_return','forward_path_drawdown'])
        summaries[str(horizon)] = {}
        for profile in ('pre-ETF-14','full-16'):
            frame = all_points[all_points['profile'] == profile]
            correlation = frame['score'].rank().corr(frame['forward_return'].rank()) if len(frame)>1 else None
            summaries[str(horizon)][profile] = {'eligible_overlapping_windows':len(frame),
                'score_return_rank_association':float(correlation) if correlation is not None and pd.notna(correlation) else None,
                'mean_forward_return':float(frame['forward_return'].mean()) if len(frame) else None,
                'mean_forward_path_drawdown':float(frame['forward_path_drawdown'].mean()) if len(frame) else None}
    return {'basis':'revised-history / modeled release lag; noncausal descriptive assessment; not trading-performance approval',
        'limitations':['Parameters selected retrospectively in 2026','Overlapping windows, small cycle sample, no out-of-sample calibration',
                      'ETF historical holes retained; 14 and 16 factor profiles are distinct','Misses and false alarms require an owner-defined research question, not invented trading thresholds'],
        'availability_by_profile':profiles,'unconditioned_forward_summaries':summaries,
        'path':[ {k:r[k] for k in ('data_day','score','status','profile','expected_weight','available_weight')} for r in rows]}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline Bitcoin Context availability and descriptive research; no provider calls')
    parser.add_argument('--root',required=True)
    parser.add_argument('--start',required=True)
    parser.add_argument('--end',required=True)
    args = parser.parse_args(argv)
    dataset = load_dataset(args.root)
    if dataset is None:
        parser.error('No retained dataset at the selected private root')
    print(json.dumps(assess(dataset,args.start,args.end),allow_nan=False))


if __name__ == '__main__':
    main()
