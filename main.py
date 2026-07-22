import sys

from traffic_ai.cli import main as cli_main
from traffic_ai.gui import main as gui_main


if __name__ == "__main__":
    if len(sys.argv) == 1:
        gui_main()
    else:
        cli_main()
