# Bifrost Governance: Virtual Key Errors

When a virtual key budget is exhausted, Bifrost rejects the request with HTTP 402. The response body has type budget_exceeded, status_code 402 and an error message such as: Budget exceeded: vk_model_config * budget exceeded: 105.5000 >= 100.0000 dollars. All applicable budgets (provider config, virtual key, team, customer) must pass. A missing virtual key returns 401 virtual_key_required. An inactive or expired virtual key returns 403 access_blocked.
