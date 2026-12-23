"""Configure PyMySQL as MySQLdb driver for seamless Windows/Linux compatibility."""

try:
    import pymysql

    # Django checks mysqlclient version >= 2.2.1; expose compatible metadata.
    pymysql.version_info = (2, 2, 1, "final", 0)
    pymysql.install_as_MySQLdb()
except ImportError:
    pass
