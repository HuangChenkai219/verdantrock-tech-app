"""One bounded anonymous log lookup; no dependency or compiler execution."""
from query_public import get

if __name__ == '__main__':
    get('wheel-build-log-public', 'https://api.github.com/repos/ursacomputing/crossbow/actions/jobs/123946205652/logs')
