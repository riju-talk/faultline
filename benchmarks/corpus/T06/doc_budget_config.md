# Bifrost Budgets and Limits

Budgets are configured per virtual key with a max_limit in USD and a reset_duration such as 1d, 1w or 1M. When the budget is exhausted the gateway answers with HTTP 402 and type budget_exceeded until the budget resets. The effective limit is max_limit plus any override amount.
