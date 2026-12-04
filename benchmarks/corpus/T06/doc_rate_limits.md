# Bifrost Rate Limits

Rate limits are set with token_max_limit and request_max_limit plus reset durations. When a rate limit is exceeded Bifrost returns HTTP 429 with type rate_limited, token_limited or request_limited. This is separate from budget handling.
