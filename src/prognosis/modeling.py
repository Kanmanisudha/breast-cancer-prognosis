"""Training-only feature preparation and Cox survival models."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


@dataclass
class Features:
    mode: str
    n_genes: int = 100

    def fit(self, clinical, expression):
        if self.mode not in {'clinical', 'gene', 'combined'}:
            raise ValueError('Unknown model mode')
        if self.mode != 'gene':
            self.age_median = clinical.age_years.median()
            self.clin_scaler = StandardScaler().fit(
                clinical[['age_years']].fillna(self.age_median))
        if self.mode != 'clinical':
            variance = expression.var(axis=0).fillna(0)
            self.genes = list(variance[variance > 0].sort_values(
                ascending=False, kind='stable').head(self.n_genes).index)
            if not self.genes:
                raise ValueError('No variable genes')
            subset = expression[self.genes]
            self.gene_medians = subset.median()
            self.gene_scaler = StandardScaler().fit(subset.fillna(self.gene_medians))
        matrix = self.transform(clinical, expression)
        self.columns = list(matrix.columns[matrix.std(axis=0) > 0])
        return self

    def transform(self, clinical, expression):
        parts = []
        if self.mode != 'gene':
            age = self.clin_scaler.transform(clinical[['age_years']].fillna(self.age_median))
            cols = {'age': age[:, 0]}
            for field, levels in [('sex', ['MALE', 'UNKNOWN']),
                                  ('stage', ['II', 'III', 'IV', 'UNKNOWN'])]:
                values = clinical[field].fillna('UNKNOWN').astype(str).str.upper()
                for level in levels:
                    cols[f'{field}_{level}'] = (values == level).astype(float).to_numpy()
            parts.append(pd.DataFrame(cols, index=clinical.index))
        if self.mode != 'clinical':
            missing = set(self.genes) - set(expression.columns)
            if missing:
                raise ValueError(f'Missing {len(missing)} required genes')
            values = self.gene_scaler.transform(expression[self.genes].fillna(self.gene_medians))
            parts.append(pd.DataFrame(values, index=clinical.index,
                                      columns=[f'gene_{g}' for g in self.genes]))
        matrix = pd.concat(parts, axis=1)
        return matrix[self.columns] if hasattr(self, 'columns') else matrix


def patient_split(clinical, seed=42):
    return train_test_split(np.arange(len(clinical)), test_size=0.2,
                            random_state=seed, stratify=clinical.pfi_event)


def fit_model(mode, clinical, expression, n_genes=100, penalizer=0.1):
    features = Features(mode, n_genes).fit(clinical, expression)
    x = features.transform(clinical, expression)
    x['duration'] = clinical.pfi_days.to_numpy()
    x['event'] = clinical.pfi_event.to_numpy()
    model = CoxPHFitter(penalizer=penalizer, l1_ratio=0.5)
    model.fit(x, duration_col='duration', event_col='event',
              fit_options={'max_steps': 200})
    return {'features': features, 'model': model}
