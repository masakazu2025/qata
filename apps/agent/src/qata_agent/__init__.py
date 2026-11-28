from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("qata-agent")
except PackageNotFoundError:  # パッケージとして入れずに、ソースから動かしたとき
    __version__ = "0.0.0"
