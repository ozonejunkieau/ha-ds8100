# Contributing to DS8100 Home Assistant Integration

Thank you for your interest in contributing! This integration was AI-generated and benefits greatly from community testing and improvements.

## Ways to Contribute

### Testing & Bug Reports

The most valuable contribution is testing on different devices and configurations:

- Different DS8100 firmware versions
- Different Bluetooth adapters
- Different Home Assistant installations (Core, OS, Container, Supervised)
- Different operating systems

When reporting issues, please include:

1. Home Assistant version
2. Integration version
3. Scanner firmware version (if known)
4. Bluetooth adapter details
5. Relevant logs (enable debug logging - see below)
6. Steps to reproduce

### Feature Requests

Open an issue describing:

- The feature you'd like
- Your use case
- Any implementation ideas

### Code Contributions

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Test thoroughly
5. Commit with clear messages
6. Push to your fork
7. Open a Pull Request

## Development Setup

### Prerequisites

- Home Assistant development environment
- Python 3.13+
- A DS8100 scanner for testing

### Local Testing

1. Clone your fork and link the integration into your HA `custom_components` directory:
   ```bash
   git clone https://github.com/YOUR_USERNAME/ha-ds8100.git
   ln -s "$PWD/ha-ds8100/custom_components/ds8100" /path/to/homeassistant/config/custom_components/ds8100
   ```

2. Restart Home Assistant

3. Enable debug logging in `configuration.yaml`:
   ```yaml
   logger:
     default: info
     logs:
       custom_components.ds8100: debug
   ```

4. View logs in Settings → System → Logs

### Automated Tests

These use a fake scanner, so no hardware is needed. In a Python 3.14 virtual environment:

```bash
tests/install_requirements.sh
python -m pytest
```

### Code Style

- Follow existing code patterns
- Use type hints
- Add docstrings to functions and classes
- Keep changes focused and minimal

## Debug Logging

To enable debug logging, add to `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.ds8100: debug
```

This will show:

- BLE connection events
- Command packets sent/received
- Response parsing
- Heartbeat status

## Pull Request Guidelines

- Keep PRs focused on a single change
- Update documentation if needed
- Add changelog entry for user-facing changes
- Test on actual hardware if possible
- Be patient - maintainers may have limited time

## Versions and Releases

Versions follow [Semantic Versioning](https://semver.org/): breaking changes raise the major version, new features the minor, fixes the patch. While the version is below 1.0.0, breaking changes raise the minor version instead.

Turn on the release check once per clone. It stops you pushing a release tag that doesn't match the files:

```bash
git config core.hooksPath .githooks
```

To release, for example, 1.2.3:

1. Set `version` in `custom_components/ds8100/manifest.json` to `1.2.3`
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [1.2.3] - YYYY-MM-DD`
3. Commit, then check it with `scripts/check_version.py --tag v1.2.3`
4. Push `main`, then tag and push the tag:
   ```bash
   git tag v1.2.3
   git push origin v1.2.3
   ```

GitHub then repeats the check, runs all validation, and publishes the release with the changelog notes. Don't create the release on the GitHub website, as that publishes it before the checks run.

## Questions?

Open a discussion or issue if you have questions about contributing.

## Code of Conduct

Be respectful and constructive. We're all here to make this integration better.
