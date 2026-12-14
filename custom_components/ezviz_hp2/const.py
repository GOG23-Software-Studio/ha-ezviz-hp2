"""Constants for EZVIZ HP2."""

DOMAIN = "ezviz_hp2"

EZVIZ_DOMAIN = "ezviz"

CONF_EZVIZ_ENTRY_ID = "ezviz_entry_id"
CONF_CLIENT_KEY = "client_key"
CONF_FEATURE_CODE = "feature_code"
CONF_TOKEN = "token"

CONF_STREAM_TYPE = "stream_type"  # 1 = main, 2 = sub
CONF_ALLOW_WEBRTC = "allow_webrtc"  # False = HLS only, go2rtc does not take the camera
CONF_VERIFICATION_CODE = "verification_code"  # Local image decryption key; never sent to EZVIZ cloud
CONF_CLEAR_VERIFICATION_CODE = "clear_verification_code"
DEFAULT_STREAM_TYPE = 1
DEFAULT_ALLOW_WEBRTC = False
