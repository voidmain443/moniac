"""``python -m moniac`` runs the ``moniac`` command."""

import sys

from .cli import main

sys.exit(main())
