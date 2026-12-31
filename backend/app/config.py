import os
from dotenv import load_dotenv

load_dotenv()

NPU_BASE_URL = os.getenv("NPU_BASE_URL")
NPU_API_KEY = os.getenv("NPU_API_KEY")
NPU_MODEL = os.getenv("NPU_MODEL")