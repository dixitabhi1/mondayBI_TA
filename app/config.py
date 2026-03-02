import os
from dotenv import load_dotenv

load_dotenv()

# Monday.com API
MONDAY_API_KEY = os.getenv("MONDAY_API_KEY")
MONDAY_API_URL = "https://api.monday.com/v2"

# Board IDs (you will update after creating boards)
DEALS_BOARD_ID = os.getenv("DEALS_BOARD_ID")
WORK_ORDERS_BOARD_ID = os.getenv("WORK_ORDERS_BOARD_ID")

# OpenAI
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
