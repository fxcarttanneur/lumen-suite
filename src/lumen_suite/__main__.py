"""Allow ``python -m lumen_suite`` as an alias of the ``lumen`` command."""

from lumen_suite.cli import main

raise SystemExit(main())
