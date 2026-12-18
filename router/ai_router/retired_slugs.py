"""Single source for retired subscription and external model slugs.

The catalogue and Claude route selection import this leaf. The installed
service loads it by file path before setting up imports. Keep it parseable
as Python 3.9 for the installer.
"""
SUBSCRIPTION = frozenset({'gpt-reserve', 'gpt-5.6-sol', 'gpt-5.6-luna'})

EXTERNAL = frozenset({
    'meta/muse-ember-1.1:free', 'meta/muse-spark-1.3-contributor',
    'minimax/minimax-m3.1-flash', 'z-ai/glm-5.3',
    'openai/gpt-6.2-astra', 'deepseek/deepseek-v4.1-flash-1017',
    '~anthropic/claude-sonnet-latest', '~anthropic/claude-fable-latest',
    '~anthropic/claude-haiku-latest', '~anthropic/claude-opus-latest',
    '~google/gemini-flash-latest', '~google/gemini-pro-latest', '~x-ai/grok-latest',
    'x-ai/grok-4.6', 'moonshotai/kimi-k3', 'anthropic/claude-opus-5',
    'anthropic/claude-sonnet-5', 'anthropic/claude-haiku-4.5', 'openai/gpt-5.6-sol',
    'openai/gpt-6-sol', 'openai/gpt-6.1-sol', 'openai/gpt-6-astra', 'openai/gpt-5.6-luna',
    'openai/gpt-5.6-terra', 'deepseek/deepseek-v4.1-flash', 'deepseek/deepseek-v4-pro',
    'deepseek/deepseek-v4-flash', 'deepseek/deepseek-v4-flash-0731', '~deepseek/deepseek-v4-flash-latest',
    'deepseek/deepseek-v4-flash-vision-exp', 'minimax/minimax-m3.1-flash:free',
    'anthropic/claude-fable-5.1', 'stepfun/step-5-preview',
})
