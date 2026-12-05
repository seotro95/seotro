import sys

from render_country import main


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['fi']):
        raise SystemExit('Usage: python render_fi_local.py [fi]')
    sys.exit(main('fi', edge_workers=2))
