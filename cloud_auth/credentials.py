import json
import boto3
from cryptography.fernet import Fernet
from .config import STORE_DIR

KEY_FILE = STORE_DIR / "master.key"
CRED_FILE = STORE_DIR / "credentials.enc"


def _fernet():
    if not KEY_FILE.exists():
        KEY_FILE.write_bytes(Fernet.generate_key())
    return Fernet(KEY_FILE.read_bytes())


def validate_aws(access_key_id, secret_access_key):
    """Asks AWS who we are. Returns the account id, or raises an error if keys are wrong."""
    sts = boto3.client("sts",
                       aws_access_key_id=access_key_id,
                       aws_secret_access_key=secret_access_key)
    return sts.get_caller_identity()["Account"]


def _load_all():
    if not CRED_FILE.exists():
        return {}
    return json.loads(_fernet().decrypt(CRED_FILE.read_bytes()))


def save_aws(user, access_key_id, secret_access_key):
    account_id = validate_aws(access_key_id, secret_access_key)   # fail early if invalid
    data = _load_all()
    data[user] = {"access_key_id": access_key_id,
                  "secret_access_key": secret_access_key,
                  "account_id": account_id}
    CRED_FILE.write_bytes(_fernet().encrypt(json.dumps(data).encode()))
    return account_id


def get_aws(user):
    return _load_all().get(user)