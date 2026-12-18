"""Allow ``python -m prism_suite`` as an alias of the ``prism`` command."""

from prism_suite.cli import main

raise SystemExit(main())
