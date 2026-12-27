"""Server and database performance analytics for the settings page."""
from __future__ import annotations

import os
import platform
import socket
import sys
import time
from datetime import datetime

import psutil
from sqlalchemy import inspect, text

from .. import config
from ..db import engine
from . import metrics

_proc = psutil.Process(os.getpid())
_proc.cpu_percent(None)
psutil.cpu_percent(None)
psutil.cpu_percent(None, percpu=True)


def _gb(b: float) -> float:
    return round(b / 1024 ** 3, 2)


def server_stats() -> dict:
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    disks = []
    seen = set()
    for p in psutil.disk_partitions(all=False):
        opts = p.opts.split(",")
        if (p.mountpoint in seen or "cdrom" in opts or "ro" in opts or p.fstype in ("", "squashfs", "iso9660", "udf")
                or p.mountpoint.startswith(("/snap", "/boot/efi"))):
            continue
        seen.add(p.mountpoint)
        try:
            u = psutil.disk_usage(p.mountpoint)
        except (PermissionError, OSError):
            continue
        disks.append({"mount": p.mountpoint, "fs": p.fstype, "total_gb": _gb(u.total), "used_gb": _gb(u.used),
                      "percent": u.percent})
    try:
        dio = psutil.disk_io_counters()
        disk_io = {"read_mb": round(dio.read_bytes / 1024 ** 2, 1), "write_mb": round(dio.write_bytes / 1024 ** 2, 1)}
    except Exception:  # noqa: BLE001
        disk_io = {}
    net = psutil.net_io_counters()
    with _proc.oneshot():
        pmem = _proc.memory_info()
        proc = {"pid": _proc.pid, "cpu_percent": round(_proc.cpu_percent(None) / max(psutil.cpu_count() or 1, 1), 1),
                "memory_mb": round(pmem.rss / 1024 ** 2, 1), "threads": _proc.num_threads(),
                "open_files": len(_safe(lambda: _proc.open_files(), [])),
                "connections": len(_safe(lambda: _proc.net_connections(), [])),
                "started": datetime.fromtimestamp(_proc.create_time()).isoformat(timespec="seconds")}
    try:
        ips = sorted({a.address for addrs in psutil.net_if_addrs().values() for a in addrs
                      if a.family == socket.AF_INET and not a.address.startswith("127.")})
    except Exception:  # noqa: BLE001
        ips = []
    cfg = config.load()
    load = None
    if hasattr(os, "getloadavg"):
        try:
            load = [round(x, 2) for x in os.getloadavg()]
        except OSError:
            load = None
    cpu_pct = psutil.cpu_percent(None)
    warnings = []
    if cpu_pct > 85:
        warnings.append("CPU usage is above 85%.")
    if vm.percent > 90:
        warnings.append("Memory usage is above 90%.")
    for d in disks:
        if d["percent"] > 90:
            warnings.append(f"Disk {d['mount']} is more than 90% full.")
    if cfg.get("https"):
        try:
            from .system import active_cert_info
            ci = active_cert_info(cfg)
            if ci.get("exists") and ci.get("days_left", 999) <= 30:
                warnings.append(f"The SSL certificate expires in {ci['days_left']} day(s). Renew it in Settings > Server.")
            if ci.get("domain_ok") is False:
                warnings.append(f"The SSL certificate does not cover the domain {cfg.get('domain')}.")
        except Exception:  # noqa: BLE001
            pass
    req = metrics.request_summary()
    if req["p95_ms"] > 1000:
        warnings.append("95% of API requests take more than 1 second.")
    return {
        "host": socket.gethostname(), "ips": ips, "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": sys.version.split()[0], "app_version": config.APP_VERSION, "port": cfg["port"], "https": cfg["https"],
        "boot_time": datetime.fromtimestamp(psutil.boot_time()).isoformat(timespec="seconds"),
        "app_uptime_s": int(time.time() - metrics.START_TIME),
        "cpu": {"model": platform.processor() or platform.machine(), "cores": psutil.cpu_count(logical=False),
                "threads": psutil.cpu_count(), "percent": cpu_pct,
                "per_core": psutil.cpu_percent(percpu=True), "load": load},
        "memory": {"total_gb": _gb(vm.total), "used_gb": _gb(vm.total - vm.available), "percent": vm.percent,
                   "swap_percent": sw.percent},
        "disks": disks, "disk_io": disk_io,
        "network": {"sent_mb": round(net.bytes_sent / 1024 ** 2, 1), "recv_mb": round(net.bytes_recv / 1024 ** 2, 1)},
        "process": proc, "requests": req, "data_dir": str(config.data_dir()), "warnings": warnings,
    }


def _safe(fn, default):
    try:
        return fn()
    except Exception:  # noqa: BLE001
        return default


def db_stats() -> dict:
    eng = engine()
    dialect = eng.dialect.name
    out: dict = {"type": "mssql" if dialect == "mssql" else "sqlite", "queries": metrics.query_summary(),
                 "pool": _safe(lambda: eng.pool.status(), ""), "warnings": []}
    t0 = time.perf_counter()
    with eng.connect() as c:
        c.execute(text("SELECT 1"))
    out["ping_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    insp = inspect(eng)
    tables = []
    with eng.connect() as c:
        for name in insp.get_table_names():
            cnt = c.execute(text(f'SELECT COUNT(*) FROM "{name}"' if dialect != "mssql" else f"SELECT COUNT(*) FROM [{name}]")).scalar()
            tables.append({"name": name, "rows": int(cnt or 0), "indexes": len(insp.get_indexes(name))})
        if dialect == "sqlite":
            pc = c.execute(text("PRAGMA page_count")).scalar() or 0
            ps = c.execute(text("PRAGMA page_size")).scalar() or 0
            fl = c.execute(text("PRAGMA freelist_count")).scalar() or 0
            jm = c.execute(text("PRAGMA journal_mode")).scalar()
            path = eng.url.database or ""
            wal = path + "-wal"
            out["details"] = {
                "file": path, "size_mb": round(pc * ps / 1024 ** 2, 2), "page_size": ps, "pages": pc,
                "free_pages": fl, "fragmentation_percent": round(fl / pc * 100, 1) if pc else 0,
                "journal_mode": jm, "wal_size_mb": round(os.path.getsize(wal) / 1024 ** 2, 2) if os.path.exists(wal) else 0,
                "sqlite_version": c.execute(text("select sqlite_version()")).scalar(),
            }
            if out["details"]["fragmentation_percent"] > 20:
                out["warnings"].append("Database has more than 20% free pages. Run 'Optimise database'.")
        else:
            out["details"] = _mssql_details(c, out)
    out["tables"] = sorted(tables, key=lambda x: x["rows"], reverse=True)
    q = out["queries"]
    if q["p95_ms"] > 200:
        out["warnings"].append("95% of queries take more than 200 ms. Check slow queries and indexes.")
    if out["ping_ms"] > 50:
        out["warnings"].append("Database round-trip is above 50 ms. Check network / server load.")
    return out


def _mssql_details(c, out: dict) -> dict:
    d: dict = {}
    d["version"] = _safe(lambda: c.execute(text("SELECT @@VERSION")).scalar().split("\n")[0], "")
    d["database"] = _safe(lambda: c.execute(text("SELECT DB_NAME()")).scalar(), "")
    d["size_mb"] = _safe(lambda: round(float(c.execute(text(
        "SELECT SUM(CAST(size AS bigint))*8/1024.0 FROM sys.database_files")).scalar()), 2), None)
    d["files"] = _safe(lambda: [dict(r._mapping) for r in c.execute(text(
        "SELECT name, type_desc AS type, CAST(size AS bigint)*8/1024 AS size_mb, physical_name AS path FROM sys.database_files"))], [])
    d["connections"] = _safe(lambda: c.execute(text(
        "SELECT COUNT(*) FROM sys.dm_exec_sessions WHERE database_id = DB_ID()")).scalar(), None)
    d["top_waits"] = _safe(lambda: [dict(r._mapping) for r in c.execute(text(
        "SELECT TOP 8 wait_type, wait_time_ms, waiting_tasks_count FROM sys.dm_os_wait_stats "
        "WHERE wait_type NOT LIKE 'SLEEP%' AND wait_type NOT LIKE 'BROKER%' AND wait_type NOT LIKE 'XE%' "
        "AND wait_type NOT IN ('LAZYWRITER_SLEEP','CHECKPOINT_QUEUE','REQUEST_FOR_DEADLOCK_SEARCH','LOGMGR_QUEUE',"
        "'DIRTY_PAGE_POLL','HADR_FILESTREAM_IOMGR_IOCOMPLETION','SQLTRACE_INCREMENTAL_FLUSH_SLEEP','WAITFOR') "
        "ORDER BY wait_time_ms DESC"))], [])
    d["expensive_queries"] = _safe(lambda: [dict(r._mapping) for r in c.execute(text(
        "SELECT TOP 8 qs.execution_count AS executions, qs.total_elapsed_time/1000 AS total_ms, "
        "qs.total_elapsed_time/qs.execution_count/1000 AS avg_ms, "
        "SUBSTRING(st.text, 1, 200) AS query FROM sys.dm_exec_query_stats qs "
        "CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st WHERE st.dbid = DB_ID() ORDER BY qs.total_elapsed_time DESC"))], [])
    d["fragmented_indexes"] = _safe(lambda: [dict(r._mapping) for r in c.execute(text(
        "SELECT TOP 10 OBJECT_NAME(ips.object_id) AS [table], i.name AS [index], "
        "CAST(ips.avg_fragmentation_in_percent AS decimal(5,1)) AS fragmentation, ips.page_count AS pages "
        "FROM sys.dm_db_index_physical_stats(DB_ID(), NULL, NULL, NULL, 'LIMITED') ips "
        "JOIN sys.indexes i ON i.object_id = ips.object_id AND i.index_id = ips.index_id "
        "WHERE ips.page_count > 50 ORDER BY ips.avg_fragmentation_in_percent DESC"))], [])
    d["missing_indexes"] = _safe(lambda: [dict(r._mapping) for r in c.execute(text(
        "SELECT TOP 5 mid.statement AS [table], mid.equality_columns AS equality, mid.inequality_columns AS inequality, "
        "CAST(migs.avg_user_impact AS decimal(5,1)) AS impact FROM sys.dm_db_missing_index_details mid "
        "JOIN sys.dm_db_missing_index_groups mig ON mid.index_handle = mig.index_handle "
        "JOIN sys.dm_db_missing_index_group_stats migs ON mig.index_group_handle = migs.group_handle "
        "WHERE mid.database_id = DB_ID() ORDER BY migs.avg_user_impact DESC"))], [])
    for ix in d.get("fragmented_indexes") or []:
        if float(ix.get("fragmentation") or 0) > 30:
            out["warnings"].append(f"Index {ix['index']} on {ix['table']} is {ix['fragmentation']}% fragmented.")
            break
    if not d["top_waits"]:
        d["note"] = "Grant VIEW SERVER STATE to the database user to see wait statistics and query statistics."
    return d


def optimise() -> str:
    eng = engine()
    with eng.connect() as c:
        if eng.dialect.name == "sqlite":
            c.execute(text("PRAGMA optimize"))
            c.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
            c.commit()
            c.exec_driver_sql("VACUUM")
            return "SQLite database optimised (optimize, checkpoint, vacuum)."
        c.execute(text("EXEC sp_updatestats"))
        c.commit()
        return "Statistics updated on SQL Server."
