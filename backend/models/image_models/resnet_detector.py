import torch.nn as nn
from torchvision import models


class ResNetDetector(nn.Module):

    def __init__(self):
        super().__init__()

        self.network = models.resnet18(
            weights=models.ResNet18_Weights.DEFAULT
        )

        in_features = self.network.fc.in_features

        self.network.fc = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, 2)
        )

    def forward(self, x):
        return self.network(x)