import React, { useMemo, useState } from 'react';
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  SortingState,
  flexRender,
  ColumnDef,
} from '@tanstack/react-table';
import { ArrowUpDown, Download } from 'lucide-react';

interface DataTableProps<T extends object> {
  data: T[];
  columns: ColumnDef<T, any>[];
  title?: string;
  csvFilename?: string;
  maxHeight?: string;
}

function downloadCsv(rows: Record<string, any>[], filename: string) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const esc = (v: any) => {
    const s = v === null || v === undefined ? '' : String(v);
    return s.includes(',') || s.includes('"') || s.includes('\n')
      ? `"${s.replace(/"/g, '""')}"`
      : s;
  };
  const csv = [
    headers.join(','),
    ...rows.map((r) => headers.map((h) => esc(r[h])).join(',')),
  ].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export function DataTable<T extends object>({
  data,
  columns,
  title,
  csvFilename = 'table_export.csv',
  maxHeight = '420px',
}: DataTableProps<T>) {
  const [sorting, setSorting] = useState<SortingState>([]);

  const table = useReactTable({
    data,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const exportRows = useMemo(() => data as Record<string, any>[], [data]);

  return (
    <div className="bq-card overflow-hidden flex flex-col">
      {(title || data.length > 0) && (
        <div className="flex items-center justify-between px-4 py-2.5 border-b border-terminal-border bg-terminal-panel2/40">
          <span className="text-xs font-semibold uppercase tracking-wider text-terminal-muted">
            {title || 'Data Table'} ({data.length})
          </span>
          {data.length > 0 && (
            <button
              onClick={() => downloadCsv(exportRows, csvFilename)}
              className="inline-flex items-center gap-1 text-xs text-terminal-accent hover:underline"
            >
              <Download className="w-3.5 h-3.5" />
              CSV
            </button>
          )}
        </div>
      )}
      <div className="overflow-auto" style={{ maxHeight }}>
        <table className="w-full text-xs border-collapse">
          <thead className="sticky top-0 bg-terminal-panel2 z-10 border-b border-terminal-border">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => {
                  const canSort = header.column.getCanSort();
                  return (
                    <th
                      key={header.id}
                      onClick={canSort ? header.column.getToggleSortingHandler() : undefined}
                      className={`px-3 py-2 font-semibold text-terminal-muted whitespace-nowrap select-none ${
                        canSort ? 'cursor-pointer hover:text-terminal-text' : ''
                      } text-left`}
                    >
                      <span className="inline-flex items-center gap-1">
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        {canSort && <ArrowUpDown className="w-3 h-3 opacity-50" />}
                      </span>
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y divide-terminal-border/60">
            {table.getRowModel().rows.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-4 py-6 text-center text-terminal-muted"
                >
                  No rows available.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr key={row.id} className="hover:bg-terminal-panel2/50 transition-colors">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-3 py-2 whitespace-nowrap">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
