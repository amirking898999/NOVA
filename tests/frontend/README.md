# Frontend smoke test (optional)

Checks the navigation, project filter, contact-form error handling and the no-WebGL fallback in jsdom.
It does not test real WebGL rendering, which needs a browser (see docs/QA_CHECKLIST.md).

    python tests/frontend/render_home.py home.html
    npm install --no-save jsdom@24
    set NOVA_HOME_HTML=home.html          (Windows cmd)   |   export NOVA_HOME_HTML=home.html   (macOS/Linux)
    node tests/frontend/smoke.mjs
