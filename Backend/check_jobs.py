import sys
sys.path.insert(0, '.')
from shared.config import Config
print('DATABASE_URL:', Config.DATABASE_URL)