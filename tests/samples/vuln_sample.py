import subprocess
import pickle

API_SECRET = "hardcoded_token_12345"


def execute_user_input(cmd: str):
    subprocess.Popen(cmd, shell=True)


def load_data(raw_bytes: bytes):
    return pickle.loads(raw_bytes)
