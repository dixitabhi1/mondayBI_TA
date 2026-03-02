import requests
from app.config import MONDAY_API_KEY, MONDAY_API_URL


class MondayAPIError(Exception):
    pass


def _make_request(query: str):
    """
    Makes a live GraphQL request to monday.com.
    No caching. Always live.
    """
    headers = {
        "Authorization": MONDAY_API_KEY,
        "Content-Type": "application/json"
    }

    response = requests.post(
        MONDAY_API_URL,
        json={"query": query},
        headers=headers
    )

    if response.status_code != 200:
        raise MondayAPIError(
            f"API call failed with status {response.status_code}: {response.text}"
        )

    data = response.json()

    if "errors" in data:
        raise MondayAPIError(f"GraphQL Error: {data['errors']}")

    return data["data"]


def fetch_board_items(board_id: str):
    """
    Fetch all items from a given board.
    Live API call.
    """
    query = f"""
    query {{
        boards(ids: {board_id}) {{
            id
            name
            items_page(limit: 500) {{
                items {{
                    id
                    name
                    column_values {{
                        id
                        text
                        value
                        column {{
                            title
                        }}
                    }}
                }}
            }}
        }}
    }}
    """

    result = _make_request(query)

    try:
        return result["boards"][0]["items_page"]["items"]
    except (KeyError, IndexError):
        raise MondayAPIError("Unexpected API response structure")


def check_monday_connectivity():
    """
    Lightweight dependency check for health endpoints.
    """
    query = """
    query {
        workspaces(limit: 1) {
            id
        }
    }
    """
    result = _make_request(query)
    try:
        _ = result["workspaces"][0]["id"]
        return True
    except (KeyError, IndexError):
        raise MondayAPIError("Connectivity check returned unexpected response structure")
