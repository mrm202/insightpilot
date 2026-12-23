import { Copy, Link, PlusSquare, Mail, Download } from "lucide-react";
import {
    DropdownMenu,
    DropdownMenuTrigger,
    DropdownMenuContent,
    DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import ExcelJS from "exceljs";
import { saveAs } from "file-saver";

const getAllTables = (message) => {
    const sqlContent = message.data?.sql_content;
    if (!Array.isArray(sqlContent)) return [];
    return sqlContent
        .filter((item) => item.type === "table" && item.data?.headers)
        .map((item) => item.data);
};

const getExportFileName = (message) => {
    const title = message.chart?.config?.title;
    return title ? title.replace(/[^a-z0-9]/gi, "_").toLowerCase() : "export_data";
};

const downloadTableCSV = (message) => {
    const tables = getAllTables(message);
    if (!tables.length) return;

    const sections = tables.map(({ headers, rows }) => {
        const csvRows = [
            headers.join(","),
            ...rows.map((row) =>
                headers.map((h) => JSON.stringify(row[h] ?? "")).join(",")
            ),
        ];
        return csvRows.join("\n");
    });

    const blob = new Blob([sections.join("\n\n\n")], {
        type: "text/csv;charset=utf-8;",
    });
    saveAs(blob, `${getExportFileName(message)}.csv`);
};

const downloadTableExcel = async (message) => {
    const tables = getAllTables(message);
    if (!tables.length) return;

    const workbook = new ExcelJS.Workbook();

    tables.forEach(({ headers, rows }, idx) => {
        const sheet = workbook.addWorksheet(`Table ${idx + 1}`);

        const headerRow = sheet.addRow(headers);
        headerRow.eachCell((cell) => {
            cell.font = { bold: true, color: { argb: "FFFFFFFF" } };
            cell.fill = {
                type: "pattern",
                pattern: "solid",
                fgColor: { argb: "FF2563EB" },
            };
            cell.alignment = { vertical: "middle", horizontal: "center" };
        });

        rows.forEach((row) => {
            sheet.addRow(headers.map((h) => row[h] ?? ""));
        });

        sheet.columns.forEach((col, i) => {
            const maxLen = Math.max(
                headers[i]?.length ?? 10,
                ...rows.map((r) => String(r[headers[i]] ?? "").length)
            );
            col.width = Math.min(maxLen + 4, 50);
        });
    });

    const buffer = await workbook.xlsx.writeBuffer();
    const blob = new Blob([buffer], {
        type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
    saveAs(blob, `${getExportFileName(message)}.xlsx`);
};

const MessageActions = ({ message }) => {
    const hasTables = getAllTables(message).length > 0;

    return (
        <div className="flex items-center gap-1">
            <div className="relative group">
                <button className="p-1.5 hover:bg-white/10 rounded transition-colors">
                    <Copy className="w-3.5 h-3.5 text-gray-300" />
                </button>
                <span className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-gray-700 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
                    Copy
                </span>
            </div>

            <div className="relative group">
                <button className="p-1.5 hover:bg-white/10 rounded transition-colors">
                    <Link className="w-3.5 h-3.5 text-gray-300" />
                </button>
                <span className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-gray-700 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
                    Link to Sources
                </span>
            </div>

            <div className="relative group">
                <button className="p-1.5 hover:bg-white/10 rounded transition-colors">
                    <PlusSquare className="w-3.5 h-3.5 text-gray-300" />
                </button>
                <span className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-gray-700 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
                    Add to Dashboard
                </span>
            </div>

            <div className="relative group">
                <button className="p-1.5 hover:bg-white/10 rounded transition-colors">
                    <Mail className="w-3.5 h-3.5 text-gray-300" />
                </button>
                <span className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-gray-700 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
                    Share as Email
                </span>
            </div>

            {hasTables && (
                <div className="relative group">
                    <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                            <button className="p-1.5 hover:bg-white/10 rounded transition-colors">
                                <Download className="w-3.5 h-3.5 text-gray-300" />
                            </button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="w-44 bg-gray-800 border-gray-700">
                            <DropdownMenuItem
                                onClick={() => downloadTableCSV(message)}
                                className="text-gray-100 focus:bg-gray-700 focus:text-white"
                            >
                                Download as CSV
                            </DropdownMenuItem>
                            <DropdownMenuItem
                                onClick={() => downloadTableExcel(message)}
                                className="text-gray-100 focus:bg-gray-700 focus:text-white"
                            >
                                Download as Excel (.xlsx)
                            </DropdownMenuItem>
                        </DropdownMenuContent>
                    </DropdownMenu>
                    <span className="absolute bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-2 py-1 bg-gray-700 text-white text-xs rounded opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap">
                        Download Data
                    </span>
                </div>
            )}
        </div>
    );
};

export default MessageActions;
