from requests.auth import HTTPBasicAuth

JIRA_BASE_SEARCH_URL = "https://jira-software.mastergo.com/issues/"
JIRA_BASE_API = "https://jira-software.mastergo.com/rest/api/2/"
AUTH = HTTPBasicAuth("OncallHelper", "oncall")
HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json"
}
