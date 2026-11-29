"""the backend teammate contract. Set M1_MODULE to wherever those functions live."""
import os, importlib


def m1():
    return importlib.import_module(os.getenv("M1_MODULE", "backend.experimentation.experiment_engine"))
