"""Decompose the fitted Cox log partial hazard around its training reference."""
import numpy as np


def explain_prediction(model, transformed, limit=6):
    if len(transformed) != 1:
        raise ValueError('Explain one profile at a time')
    coefficients = model.params_
    reference = model._norm_mean.reindex(coefficients.index)
    values = transformed.loc[:, coefficients.index].iloc[0]
    contributions = (values - reference) * coefficients
    if not np.isfinite(contributions.to_numpy()).all():
        raise ValueError('Non-finite model contribution')
    grouped = {}
    for name, value in contributions.items():
        if name == 'age':
            label = 'Age at diagnosis'
        elif name.startswith('sex_'):
            label = 'Recorded sex'
        elif name.startswith('stage_'):
            label = 'Pathologic stage'
        elif name.startswith('gene_'):
            label = 'Gene ' + name[5:]
        else:
            label = name
        grouped[label] = grouped.get(label, 0.) + float(value)
    ranked = sorted(grouped.items(), key=lambda item: abs(item[1]), reverse=True)
    total = float(model.predict_log_partial_hazard(transformed).iloc[0])
    if not np.isclose(sum(grouped.values()), total, atol=1e-7, rtol=1e-6):
        raise ValueError('Contribution sum differs from model log hazard')
    return {'reference': 'Training mean of transformed features', 'log_relative_hazard': total,
            'factors': [{'feature': name, 'contribution': value} for name, value in ranked[:limit]],
            'other_contribution': float(sum(value for _, value in ranked[limit:]))}
