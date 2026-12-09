"""Internal protocol and logging constants."""

MAX_ERROR_BODY_LENGTH = 200
MAX_LOGGED_BODY_LENGTH = 4096

SYSTEM_ONE_PATH = "/v1/systemone"
MODELS_PATH = "/v1/models"
INFER_PATH = "/v1/infer"
FILES_PATH = "/v1/files"
BATCHES_PATH = "/v1/batches"
SDK_NAME = "inola-sdk"
LOGGER_NAME = "inola_sdk"
JSON_CONTENT_TYPE = "application/json"

AUTHORIZATION_HEADER = "Authorization"
ACCEPT_HEADER = "Accept"
CONTENT_TYPE_HEADER = "Content-Type"
CONTENT_ENCODING_HEADER = "Content-Encoding"
USER_AGENT_HEADER = "User-Agent"
SDK_HEADER = "X-Inola-SDK"
RUNTIME_HEADER = "X-Inola-Runtime"
RETRY_COUNT_HEADER = "X-Inola-Retry-Count"
REQUEST_ID_HEADER = "x-request-id"
RETRY_AFTER_HEADER = "retry-after"
RETRY_AFTER_MS_HEADER = "retry-after-ms"
SECRET_HEADERS = frozenset({"authorization", "proxy-authorization", "x-api-key", "api-key", "cookie", "set-cookie"})
