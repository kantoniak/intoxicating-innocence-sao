## Mask generator

```
# Install uv if not available
sudo apt install pipx && pipx install uv

# Create and activate venv
uv venv ~/.venvs/intoxicating-innocence-sao --python 3.13

# Add env to activation/deactivation
echo 'export UV_PROJECT_ENVIRONMENT="$VIRTUAL_ENV"' >> ~/.venvs/intoxicating-innocence-sao/bin/activate
sed -i 's/deactivate () {/deactivate () {\n    unset UV_PROJECT_ENVIRONMENT/' ~/.venvs/intoxicating-innocence-sao/bin/activate

# Activate the env and install deps
source ~/.venvs/intoxicating-innocence-sao/bin/activate
uv sync

# Generate mask
uv run mask-generator.py
```
