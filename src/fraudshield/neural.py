import numpy as np
import torch
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.metrics import average_precision_score
from torch import nn


class Network(ClassifierMixin, BaseEstimator):
    def __init__(self, seed, epochs):
        self.seed = seed
        self.epochs = epochs

    def fit(self, x, y, sample_weight, validation=None):
        torch.manual_seed(self.seed)
        torch.set_num_threads(2)
        x = torch.as_tensor(x, dtype=torch.float32)
        y = torch.as_tensor(np.array(y), dtype=torch.float32)
        weights = torch.as_tensor(sample_weight, dtype=torch.float32)
        self.classes_ = np.arange(2)
        self.net_ = nn.Sequential(
            nn.Linear(x.size(1), 64),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, 1),
        )
        optimizer = torch.optim.Adam(self.net_.parameters())
        best = -1
        for epoch in range(self.epochs):
            self.net_.train()
            for i in torch.randperm(len(x)).split(512):
                optimizer.zero_grad()
                loss = nn.BCEWithLogitsLoss(weight=weights[i])(
                    self.net_(x[i]).flatten(), y[i]
                )
                loss.backward()
                optimizer.step()
            if validation is not None:
                xs, ys = validation
                score = average_precision_score(ys, self.predict_proba(xs)[:, 1])
                if score > best:
                    self.best_epoch_ = epoch + 1
                    best = score
                elif epoch + 1 - self.best_epoch_ >= 5:
                    break
        return self

    @torch.no_grad()
    def predict_proba(self, x):
        self.net_.eval()
        p = (
            self.net_(torch.as_tensor(x, dtype=torch.float32))
            .flatten()
            .sigmoid()
            .numpy()
        )
        return np.column_stack([1 - p, p])
