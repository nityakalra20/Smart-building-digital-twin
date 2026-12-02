"""
data_loader.py - Kept for backwards compatibility.

The dataset code now lives in dataset_loader.py. This wrapper returns the
records of one dataset file (default: datatraining.txt).
"""

from dataset_loader import dataset_dir, load_file


def load_occupancy_dataset(file_path=None, limit=None):
    records, _report = load_file(file_path or dataset_dir() / "datatraining.txt")
    return records[:limit] if limit is not None else records
