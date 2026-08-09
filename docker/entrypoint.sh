#!/bin/bash
set -euo pipefail

case "${1:-}" in
  export)
    shift
    exec python3 /opt/go2-mid360-sim/sim/mid360_sim.py export "$@"
    ;;
  score)
    shift
    exec python3 /opt/go2-mid360-sim/harness/score_session.py "$@"
    ;;
  test)
    shift
    exec python3 -m unittest discover -s /opt/go2-mid360-sim/tests "$@"
    ;;
  help|"")
    echo "usage: export [ARGS] | score [ARGS] | COMMAND [ARGS]"
    ;;
  *)
    exec "$@"
    ;;
esac
