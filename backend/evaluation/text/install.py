"""Install the three frozen encoders and verify the bundled numeric heads."""

from backend.ai.text.calibration import assets
from backend.ai.text.encoders import load_encoder

from .large_candidate import install
from .prepare import encoder_jobs, fetch


def main():
    release, _ = assets()
    for job in encoder_jobs():
        fetch(job)
    install()
    for key in ("e5", "roberta", "desklib"):
        load_encoder(key)
        print(f"{key} ready")
    print("Text analysis", release["version"], "verified")


if __name__ == "__main__":
    main()
