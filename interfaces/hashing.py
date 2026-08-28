import hashlib
import uuid
from werkzeug.security import check_password_hash, generate_password_hash

#-------------Hashing----------------------------#
#for encrypting the password in the database
def hash_password(password):
    return generate_password_hash(password, method='scrypt')

#for decrypting the password in the database - returns True if correct
def check_password(hashed_password, user_password):
    if not hashed_password:
        return False
    if ':' in hashed_password and not hashed_password.startswith(('scrypt:', 'pbkdf2:')):
        password, salt = hashed_password.split(':', 1)
        expected = hashlib.sha256(salt.encode() + user_password.encode()).hexdigest()
        return password == expected
    return check_password_hash(hashed_password, user_password)

def needs_rehash(hashed_password):
    return ':' in hashed_password and not hashed_password.startswith(('scrypt:', 'pbkdf2:'))