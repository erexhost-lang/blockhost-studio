'use client';

import React, { useState, useEffect } from 'react';
import { 
  Database, 
  Table as TableIcon, 
  Code, 
  RotateCw, 
  Zap, 
  Play, 
  ChevronLeft, 
  ChevronRight, 
  Loader2, 
  AlertCircle,
  CheckCircle2
} from 'lucide-react';
import { apiFetch, TableInfo, TableDataResponse } from '@/lib/api';

interface DataStudioPanelProps {
  projectId: string;
}

export default function DataStudioPanel({ projectId }: DataStudioPanelProps) {
  const [dbInfo, setDbInfo] = useState<{ dialect: string; display_target: string } | null>(null);
  const [tables, setTables] = useState<TableInfo[]>([]);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [tableData, setTableData] = useState<TableDataResponse | null>(null);
  const [viewMode, setViewMode] = useState<'tables' | 'sql'>('tables');

  // SQL Console state
  const [sqlQuery, setSqlQuery] = useState('SELECT * FROM sqlite_master WHERE type="table";');
  const [sqlResult, setSqlResult] = useState<any>(null);
  const [executingSql, setExecutingSql] = useState(false);
  const [sqlError, setSqlError] = useState<string | null>(null);

  // Pagination & Loading
  const [limit, setLimit] = useState(50);
  const [offset, setOffset] = useState(0);
  const [loadingTables, setLoadingTables] = useState(true);
  const [loadingData, setLoadingData] = useState(false);
  const [upgradingPostgres, setUpgradingPostgres] = useState(false);
  const [upgradeMsg, setUpgradeMsg] = useState<string | null>(null);

  // Fetch DB dialect & tables
  const fetchDbInfoAndTables = async () => {
    setLoadingTables(true);
    try {
      const info = await apiFetch<{ dialect: string; display_target: string }>(
        `/api/projects/${projectId}/database/info`
      );
      setDbInfo(info);
      if (info?.dialect === 'postgresql') {
        setSqlQuery('SELECT table_name FROM information_schema.tables WHERE table_schema = \'public\';');
      }

      const tableList = await apiFetch<{ tables: TableInfo[] }>(
        `/api/projects/${projectId}/database/tables`
      );
      const tbls = tableList?.tables || [];
      setTables(tbls);

      if (!selectedTable && tbls.length > 0) {
        setSelectedTable(tbls[0].name);
        fetchTableData(tbls[0].name, 0);
      }
    } catch (e) {
      console.error('Failed to load database info:', e);
    } finally {
      setLoadingTables(false);
    }
  };

  useEffect(() => {
    fetchDbInfoAndTables();
  }, [projectId]);

  // Fetch data for selected table
  const fetchTableData = async (tableName: string, newOffset: number = 0) => {
    setLoadingData(true);
    setOffset(newOffset);
    try {
      const data = await apiFetch<TableDataResponse>(
        `/api/projects/${projectId}/database/tables/${tableName}?limit=${limit}&offset=${newOffset}`
      );
      setTableData(data);
    } catch (e) {
      console.error('Failed to load table data:', e);
    } finally {
      setLoadingData(false);
    }
  };

  // Run SQL query
  const handleExecuteSql = async () => {
    if (!sqlQuery.trim() || executingSql) return;
    setExecutingSql(true);
    setSqlError(null);
    setSqlResult(null);

    try {
      const res = await apiFetch(`/api/projects/${projectId}/database/query`, {
        method: 'POST',
        body: JSON.stringify({ query: sqlQuery }),
      });
      setSqlResult(res);
      // If mutation, refresh tables
      if (res?.type === 'mutation') {
        fetchDbInfoAndTables();
      }
    } catch (e: any) {
      setSqlError(e.message || 'SQL execution failed');
    } finally {
      setExecutingSql(false);
    }
  };

  // 1-Click Upgrade to Blockhost Postgres
  const handleUpgradeToPostgres = async () => {
    if (upgradingPostgres) return;
    setUpgradingPostgres(true);
    setUpgradeMsg(null);

    try {
      const res = await apiFetch(
        `/api/projects/${projectId}/database/provision-blockhost-postgres`,
        { method: 'POST' }
      );
      setUpgradeMsg('Successfully provisioned Blockhost Managed PostgreSQL 16!');
      fetchDbInfoAndTables();
    } catch (e: any) {
      setUpgradeMsg(`Upgrade failed: ${e.message}`);
    } finally {
      setUpgradingPostgres(false);
    }
  };

  const isPostgres = dbInfo?.dialect === 'postgresql';

  return (
    <div className="flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Top Bar */}
      <div className="h-11 px-4 border-b border-zinc-800/80 flex items-center justify-between gap-3 bg-zinc-900/60 shrink-0">
        <div className="flex items-center gap-2">
          <Database className="w-4 h-4 text-pink-400" />
          <span className="text-xs font-bold text-white">Universal Data Studio</span>
          <span
            className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-medium border ${
              isPostgres
                ? 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30'
                : 'bg-pink-500/10 text-pink-400 border-pink-500/30'
            }`}
          >
            {dbInfo?.display_target || (isPostgres ? 'PostgreSQL 16' : 'SQLite')}
          </span>
        </div>

        {/* View Mode Toggle */}
        <div className="flex items-center gap-2">
          <div className="flex items-center p-0.5 rounded-lg bg-zinc-900 border border-zinc-800 text-xs">
            <button
              onClick={() => setViewMode('tables')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-colors ${
                viewMode === 'tables' ? 'bg-zinc-800 text-white' : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <TableIcon className="w-3.5 h-3.5" />
              <span>Tables</span>
            </button>
            <button
              onClick={() => setViewMode('sql')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-colors ${
                viewMode === 'sql' ? 'bg-zinc-800 text-white' : 'text-zinc-400 hover:text-zinc-200'
              }`}
            >
              <Code className="w-3.5 h-3.5" />
              <span>SQL Console</span>
            </button>
          </div>

          {/* 1-Click Upgrade to Postgres */}
          {!isPostgres && (
            <button
              onClick={handleUpgradeToPostgres}
              disabled={upgradingPostgres}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white text-xs font-bold shadow-md shadow-indigo-500/20 transition-all cursor-pointer disabled:opacity-50"
            >
              <Zap className="w-3.5 h-3.5 fill-current" />
              <span>{upgradingPostgres ? 'Provisioning...' : '⚡ Upgrade to Postgres'}</span>
            </button>
          )}

          <button
            onClick={fetchDbInfoAndTables}
            title="Refresh database"
            className="p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
          >
            <RotateCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {upgradeMsg && (
        <div className="px-4 py-2 bg-pink-950/40 border-b border-pink-500/30 text-xs text-pink-300 flex items-center justify-between">
          <span>{upgradeMsg}</span>
          <button onClick={() => setUpgradeMsg(null)} className="text-zinc-400 hover:text-white">✕</button>
        </div>
      )}

      {/* Main View Area */}
      {viewMode === 'tables' ? (
        <div className="flex-1 flex overflow-hidden">
          {/* Tables Sidebar */}
          <div className="w-56 border-r border-zinc-800/80 bg-zinc-950 flex flex-col shrink-0">
            <div className="h-9 px-3 border-b border-zinc-800/80 flex items-center bg-zinc-900/40">
              <span className="text-[11px] font-mono font-bold text-zinc-400 uppercase tracking-wider">
                Tables ({tables.length})
              </span>
            </div>

            <div className="flex-1 overflow-y-auto p-2 space-y-1">
              {loadingTables ? (
                <div className="flex items-center justify-center p-6 text-zinc-500 text-xs">
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                  <span>Loading...</span>
                </div>
              ) : tables.length === 0 ? (
                <div className="p-4 text-center text-xs text-zinc-500">No tables found.</div>
              ) : (
                tables.map((t) => (
                  <button
                    key={t.name}
                    onClick={() => {
                      setSelectedTable(t.name);
                      fetchTableData(t.name, 0);
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs font-mono text-left transition-colors ${
                      selectedTable === t.name
                        ? 'bg-pink-500/10 text-pink-400 font-bold'
                        : 'text-zinc-300 hover:bg-zinc-900 hover:text-white'
                    }`}
                  >
                    <span className="truncate">{t.name}</span>
                    <span className="text-[10px] text-zinc-500 bg-zinc-800 px-1.5 py-0.2 rounded-full">
                      {t.row_count}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>

          {/* Table Data Grid */}
          <div className="flex-1 flex flex-col overflow-hidden bg-zinc-950">
            {/* Table Header & Pagination */}
            <div className="h-10 px-4 border-b border-zinc-800/80 flex items-center justify-between bg-zinc-900/30 shrink-0">
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono font-bold text-white">
                  {selectedTable || 'No table selected'}
                </span>
                {tableData && (
                  <span className="text-[11px] text-zinc-500 font-mono">
                    ({tableData.total} rows total)
                  </span>
                )}
              </div>

              {tableData && tableData.total > limit && (
                <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
                  <span>
                    {offset + 1}-{Math.min(offset + limit, tableData.total)} of {tableData.total}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => fetchTableData(selectedTable!, Math.max(0, offset - limit))}
                      disabled={offset === 0 || loadingData}
                      className="p-1 rounded bg-zinc-800 hover:bg-zinc-700 disabled:opacity-40"
                    >
                      <ChevronLeft className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => fetchTableData(selectedTable!, offset + limit)}
                      disabled={offset + limit >= tableData.total || loadingData}
                      className="p-1 rounded bg-zinc-800 hover:bg-zinc-700 disabled:opacity-40"
                    >
                      <ChevronRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Grid Viewport */}
            <div className="flex-1 overflow-auto relative">
              {loadingData ? (
                <div className="absolute inset-0 bg-zinc-950/60 backdrop-blur-sm flex items-center justify-center gap-2 text-xs text-zinc-400">
                  <Loader2 className="w-5 h-5 text-pink-500 animate-spin" />
                  <span>Loading table rows...</span>
                </div>
              ) : null}

              {tableData && tableData.columns.length > 0 ? (
                <table className="w-full text-left text-xs font-mono border-collapse">
                  <thead className="bg-zinc-900 sticky top-0 z-10 border-b border-zinc-800">
                    <tr>
                      {tableData.columns.map((col) => (
                        <th key={col} className="px-4 py-2.5 font-bold text-zinc-300 whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800/60">
                    {tableData.rows.length === 0 ? (
                      <tr>
                        <td
                          colSpan={tableData.columns.length}
                          className="px-4 py-8 text-center text-zinc-500"
                        >
                          Table is empty.
                        </td>
                      </tr>
                    ) : (
                      tableData.rows.map((row, idx) => (
                        <tr key={idx} className="hover:bg-zinc-900/50 transition-colors">
                          {tableData.columns.map((col) => {
                            const val = row[col];
                            return (
                              <td key={col} className="px-4 py-2 text-zinc-300 max-w-xs truncate">
                                {val === null ? (
                                  <span className="text-zinc-600 italic">NULL</span>
                                ) : typeof val === 'object' ? (
                                  JSON.stringify(val)
                                ) : (
                                  String(val)
                                )}
                              </td>
                            );
                          })}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              ) : (
                <div className="h-full flex items-center justify-center text-zinc-500 text-xs font-mono">
                  Select a table from the sidebar to inspect its records.
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        /* SQL Console View */
        <div className="flex-1 flex flex-col overflow-hidden bg-zinc-950 p-4 space-y-4">
          <div className="relative">
            <textarea
              rows={4}
              value={sqlQuery}
              onChange={(e) => setSqlQuery(e.target.value)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                  e.preventDefault();
                  handleExecuteSql();
                }
              }}
              placeholder="SELECT * FROM table LIMIT 10;"
              className="w-full p-3 bg-zinc-900 border border-zinc-800 rounded-xl text-xs font-mono text-white placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors resize-none"
            />

            <button
              onClick={handleExecuteSql}
              disabled={executingSql || !sqlQuery.trim()}
              className="absolute right-3 bottom-3 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white text-xs font-bold shadow-md transition-all disabled:opacity-40 cursor-pointer"
            >
              {executingSql ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5 fill-current" />}
              <span>Execute (Ctrl+Enter)</span>
            </button>
          </div>

          {/* SQL Output Viewport */}
          <div className="flex-1 border border-zinc-800/80 rounded-xl bg-zinc-900/40 overflow-auto p-3">
            {sqlError && (
              <div className="p-3 rounded-lg bg-rose-950/60 border border-rose-500/30 flex items-center gap-2 text-rose-300 text-xs font-mono">
                <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{sqlError}</span>
              </div>
            )}

            {sqlResult && (
              <div>
                {sqlResult.type === 'mutation' ? (
                  <div className="flex items-center gap-2 text-emerald-400 text-xs font-mono">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Query executed successfully. Affected rows: {sqlResult.affected_rows ?? 0}</span>
                  </div>
                ) : sqlResult.columns ? (
                  <table className="w-full text-left text-xs font-mono border-collapse">
                    <thead className="bg-zinc-900 sticky top-0 z-10 border-b border-zinc-800">
                      <tr>
                        {sqlResult.columns.map((c: string) => (
                          <th key={c} className="px-3 py-2 text-zinc-300 font-bold whitespace-nowrap">
                            {c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-800/60">
                      {sqlResult.rows?.map((row: any, rIdx: number) => (
                        <tr key={rIdx} className="hover:bg-zinc-900/50">
                          {sqlResult.columns.map((c: string) => (
                            <td key={c} className="px-3 py-1.5 text-zinc-300 max-w-xs truncate">
                              {row[c] === null ? (
                                <span className="text-zinc-600 italic">NULL</span>
                              ) : (
                                String(row[c])
                              )}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : null}
              </div>
            )}

            {!sqlError && !sqlResult && (
              <div className="h-full flex items-center justify-center text-zinc-600 text-xs font-mono">
                Write a SQL query above and click Execute.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
