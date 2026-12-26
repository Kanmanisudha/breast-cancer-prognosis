"""Evaluate locked models on the saved test partition using censoring-aware metrics."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter
from lifelines.utils import concordance_index

from .tune import MODES, load_partition, subset


def censor_survival(train):
    return KaplanMeierFitter().fit(train.pfi_days, event_observed=1 - train.pfi_event)


def brier_terms(test, survival, horizon, censor):
    times = test.pfi_days.to_numpy()
    events = test.pfi_event.to_numpy().astype(bool)
    survival = np.asarray(survival)
    terms = np.zeros(len(test))
    failed = events & (times <= horizon)
    alive = times > horizon
    if failed.any():
        weights = np.asarray(censor.predict(np.nextafter(times[failed], -np.inf)))
        if (weights <= 0).any():
            raise ValueError('Insufficient censoring support')
        terms[failed] = survival[failed] ** 2 / weights
    g = float(censor.predict(horizon))
    if g <= 0:
        raise ValueError('Insufficient censoring support')
    terms[alive] = (1 - survival[alive]) ** 2 / g
    return terms


def interval(values):
    return [float(x) for x in np.quantile(values, [0.025, 0.975])]


def calibration(test, risk, horizon):
    groups = pd.qcut(pd.Series(risk), 3, labels=False, duplicates='drop')
    if groups.isna().all():
        groups = pd.Series(np.zeros(len(risk), dtype=int))
    result = []
    for group in sorted(groups.dropna().unique()):
        mask = groups.to_numpy() == group
        c = test.iloc[np.flatnonzero(mask)]
        at_risk = int((c.pfi_days >= horizon).sum())
        row = {'group': int(group) + 1, 'patients': len(c), 'at_risk': at_risk,
               'mean_predicted_risk': float(np.mean(risk[mask])),
               'observed_risk': None, 'observed_risk_ci': None}
        if at_risk >= 10:
            km = KaplanMeierFitter().fit(c.pfi_days, event_observed=c.pfi_event)
            row['observed_risk'] = 1 - float(km.predict(horizon))
            ci = km.confidence_interval_survival_function_.loc[:horizon].iloc[-1].to_numpy()
            row['observed_risk_ci'] = [1 - float(ci[1]), 1 - float(ci[0])]
        result.append(row)
    return result


def evaluate(train, test, expression, model_dir, bootstrap=300):
    censor = censor_survival(train)
    rng = np.random.default_rng(42)
    risks, curves = {}, {}
    horizons = [365.25 * 3, 365.25 * 5]
    supported = [h for h in horizons if (train.pfi_days >= h).sum() >= 20
                 and (test.pfi_days >= h).sum() >= 10 and float(censor.predict(h)) >= 0.1]
    for mode in MODES:
        bundle = joblib.load(model_dir / f'{mode}.joblib')
        x = bundle['features'].transform(test, expression)
        risks[mode] = bundle['model'].predict_log_partial_hazard(x).to_numpy()
        if supported:
            curves[mode] = bundle['model'].predict_survival_function(x, times=supported).to_numpy()
    scores = {m: float(concordance_index(test.pfi_days, -risks[m], test.pfi_event)) for m in MODES}
    boot_scores = {m: [] for m in MODES}
    for _ in range(bootstrap):
        idx = rng.integers(0, len(test), len(test))
        try:
            values = {m: float(concordance_index(test.pfi_days.to_numpy()[idx],
                       -risks[m][idx], test.pfi_event.to_numpy()[idx])) for m in MODES}
        except ZeroDivisionError:
            continue
        for m in MODES:
            boot_scores[m].append(values[m])
    output = {'evaluation_status': 'Exploratory: test partition was viewed during initial diagnostic evaluation',
              'test_patients': len(test), 'test_events': int(test.pfi_event.sum()),
              'bootstrap_replicates': len(boot_scores['clinical']),
              'supported_horizons_days': supported,
              'suppressed_horizons_days': [h for h in horizons if h not in supported],
              'models': {}, 'paired_concordance_differences': {}}
    for m in MODES:
        metrics = {'concordance': scores[m], 'concordance_ci': interval(boot_scores[m]),
                   'horizons': []}
        for j, h in enumerate(supported):
            survival = curves[m][j]
            terms = brier_terms(test, survival, h, censor)
            metrics['horizons'].append({'days': h, 'ipcw_brier': float(terms.mean()),
                'calibration': calibration(test, 1 - survival, h)})
        output['models'][m] = metrics
    for base in ('clinical', 'gene'):
        delta = np.array(boot_scores['combined']) - np.array(boot_scores[base])
        output['paired_concordance_differences'][f'combined_minus_{base}'] = {
            'difference': scores['combined'] - scores[base], 'ci': interval(delta)}
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--split', type=Path, default=Path('models/phase2/split.tsv'))
    parser.add_argument('--models', type=Path, default=Path('models/phase3_revised'))
    args = parser.parse_args()
    if not (args.models / 'selected_penalties.json').exists():
        raise ValueError('Complete tuning before evaluating')
    destination = args.models / 'held_out_evaluation.json'
    if destination.exists():
        raise FileExistsError('Held-out evaluation already exists. Preserve the locked evaluation.')
    c, e, partition = load_partition(args.data, args.split)
    train = c.loc[partition.eq('train')].reset_index(drop=True)
    test, expression = subset(c, e, np.flatnonzero(partition.eq('test')))
    result = evaluate(train, test, expression, args.models)
    destination.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
