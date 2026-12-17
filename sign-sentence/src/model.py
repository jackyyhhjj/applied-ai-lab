import torch
import torch.nn as nn


class TemporalBlock(nn.Module):
    def __init__(self, channels, kernel_size, dropout):
        super().__init__()
        padding = kernel_size // 2
        self.net = nn.Sequential(
            nn.Conv1d(channels, channels, kernel_size, padding=padding, groups=channels),
            nn.BatchNorm1d(channels),
            nn.SiLU(),
            nn.Conv1d(channels, channels, 1),
            nn.BatchNorm1d(channels),
            nn.SiLU(),
            nn.Dropout(dropout),
        )

    def forward(self, x):
        return x + self.net(x)


class AttentionPool(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.score = nn.Sequential(
            nn.Conv1d(channels, channels // 2, 1),
            nn.Tanh(),
            nn.Conv1d(channels // 2, 1, 1),
        )

    def forward(self, x):
        weights = torch.softmax(self.score(x), dim=-1)
        return torch.sum(x * weights, dim=-1)


class SignSentenceNet(nn.Module):
    def __init__(self, input_dim=154, num_classes=10, hidden_channels=128, dropout=0.2):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv1d(input_dim, hidden_channels, 3, padding=1),
            nn.BatchNorm1d(hidden_channels),
            nn.SiLU(),
        )
        self.multi_scale = nn.ModuleList(
            [
                nn.Conv1d(hidden_channels, hidden_channels, 3, padding=1, groups=hidden_channels),
                nn.Conv1d(hidden_channels, hidden_channels, 5, padding=2, groups=hidden_channels),
                nn.Conv1d(hidden_channels, hidden_channels, 7, padding=3, groups=hidden_channels),
            ]
        )
        self.fuse = nn.Sequential(
            nn.Conv1d(hidden_channels * 3, hidden_channels, 1),
            nn.BatchNorm1d(hidden_channels),
            nn.SiLU(),
        )
        self.blocks = nn.Sequential(
            TemporalBlock(hidden_channels, 5, dropout),
            TemporalBlock(hidden_channels, 5, dropout),
            TemporalBlock(hidden_channels, 3, dropout),
        )
        self.pool = AttentionPool(hidden_channels)
        self.classifier = nn.Sequential(
            nn.Linear(hidden_channels, hidden_channels // 2),
            nn.SiLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_channels // 2, num_classes),
        )

    def forward(self, x):
        # x: [batch, time, feature]
        if x.ndim != 3:
            raise ValueError("Expected [batch, time, feature].")
        x = x.transpose(1, 2)
        x = self.stem(x)
        x = self.fuse(torch.cat([branch(x) for branch in self.multi_scale], dim=1))
        x = self.blocks(x)
        x = self.pool(x)
        return self.classifier(x)


def count_parameters(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
