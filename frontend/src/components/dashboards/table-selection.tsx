import { useState } from 'react';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/button';


interface TableSelectionProps {
    allTablesData?: { tables_data: Record<string, any> };
    selectedTables: Array<{ value: string; label: string }>;
    setSelectedTables: (tables: Array<{ value: string; label: string }>) => void;
}

export default function TableSelection({ allTablesData, selectedTables, setSelectedTables }: TableSelectionProps) {


    const [isTableModalOpen, setIsTableModalOpen] = useState(false);
    const [tempSelectedTables, setTempSelectedTables] = useState<Array<{ value: string; label: string }>>([]);
    const [isPublic, setIsPublic] = useState(false);

    // Helper function to format table names
    const formatTableName = (tableName: string) => {
        return tableName.replace(/_/g, ' ').split(' ').map(word =>
            word.charAt(0).toUpperCase() + word.slice(1)
        ).join(' ');
    };

    // Get all available tables
    const availableTables = allTablesData?.tables_data
        ? Object.keys(allTablesData.tables_data).map(tableName => ({
            value: tableName,
            label: formatTableName(tableName)
        }))
        : [];

    // Check if all tables are selected
    const isAllSelected = tempSelectedTables.length === availableTables.length && availableTables.length > 0;

    // Handle select all
    const handleSelectAll = () => {
        if (isAllSelected) {
            setTempSelectedTables([]);
        } else {
            setTempSelectedTables([...availableTables]);
        }
    };

    // Handle individual table selection
    const handleTableToggle = (table: { value: string; label: string }) => {
        const isSelected = tempSelectedTables.some(t => t.value === table.value);
        if (isSelected) {
            setTempSelectedTables(tempSelectedTables.filter(t => t.value !== table.value));
        } else {
            setTempSelectedTables([...tempSelectedTables, table]);
        }
    };

    // Confirm selection and close modal
    const handleConfirmSelection = () => {
        setSelectedTables([...tempSelectedTables]);
        setIsTableModalOpen(false);
    };

    // Cancel and close modal
    const handleCancelSelection = () => {
        setIsTableModalOpen(false);
    };

    // Open modal and initialize temp selection
    const handleOpenModal = () => {
        setTempSelectedTables([...selectedTables]);
        setIsTableModalOpen(true);
    };


    return (
        <div className="w-full flex items-center justify-between gap-8">
            <div className="flex flex-col gap-2 justify-between h-full">
                <label htmlFor="is-public" className="block text-gray-700 font-semibold mb-2">
                    {isPublic ? 'Public Dashboard' : 'Private Dashboard'}
                </label>
                <Switch
                    id="is-public"
                    checked={isPublic}
                    onCheckedChange={setIsPublic}
                />
            </div>
            <div className="flex-1">
                <div className="space-y-2">
                    <Button
                        type="button"
                        onClick={handleOpenModal}
                        className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] text-gray-100 font-semibold justify-start"
                    >
                        <span className="flex items-center gap-4">
                            <span>Select Tables</span>
                            {selectedTables.length > 0 && (
                                <span className="bg-blue-100 text-blue-800 text-xs font-semibold px-2 py-0.5 rounded">
                                    {selectedTables.length} selected
                                </span>
                            )}
                        </span>
                    </Button>

                    {selectedTables.length > 0 && (
                        <div className="flex flex-wrap gap-2 p-2 bg-gray-50 rounded border border-gray-200">
                            {selectedTables.map((table) => (
                                <span
                                    key={table.value}
                                    className="inline-flex items-center gap-1 bg-blue-50 text-blue-800 text-sm px-3 py-1 rounded"
                                >
                                    {table.label}
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            setSelectedTables(selectedTables.filter(t => t.value !== table.value));
                                        }}
                                        className="hover:text-blue-600"
                                    >
                                        ×
                                    </button>
                                </span>
                            ))}
                        </div>
                    )}
                </div>
            </div>

            {/* Full Screen Modal */}
            {isTableModalOpen && (
                <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
                    <div className="bg-white rounded-lg shadow-xl w-full max-w-4xl max-h-[90vh] flex flex-col">
                        {/* Modal Header */}
                        <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
                            <h3 className="text-xl font-semibold text-gray-900">Select Data Tables</h3>
                            <button
                                onClick={handleCancelSelection}
                                className="text-gray-400 hover:text-gray-600 text-2xl leading-none"
                            >
                                ×
                            </button>
                        </div>

                        {/* Modal Body - Scrollable Table */}
                        <div className="flex-1 overflow-auto p-6">
                            <table className="w-full border-collapse">
                                <thead className="sticky top-0 bg-gray-50 border-b border-gray-200">
                                    <tr>
                                        <th className="text-left p-3 w-12">
                                            <input
                                                type="checkbox"
                                                checked={isAllSelected}
                                                onChange={handleSelectAll}
                                                className="w-4 h-4 text-blue-600 rounded border-gray-300 focus:ring-blue-500"
                                            />
                                        </th>
                                        <th className="text-left p-3 font-semibold text-gray-700">
                                            Table Name
                                            {availableTables.length > 0 && (
                                                <span className="ml-2 text-sm font-normal text-gray-500">
                                                    ({tempSelectedTables.length} of {availableTables.length} selected)
                                                </span>
                                            )}
                                        </th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {availableTables.length === 0 ? (
                                        <tr>
                                            <td colSpan={2} className="text-center py-8 text-gray-500">
                                                No tables available
                                            </td>
                                        </tr>
                                    ) : (
                                        availableTables.map((table) => {
                                            const isSelected = tempSelectedTables.some(t => t.value === table.value);
                                            return (
                                                <tr
                                                    key={table.value}
                                                    className={`border-b border-gray-100 hover:bg-gray-50 cursor-pointer ${isSelected ? 'bg-blue-50' : ''
                                                        }`}
                                                    onClick={() => handleTableToggle(table)}
                                                >
                                                    <td className="p-3">
                                                        <input
                                                            type="checkbox"
                                                            checked={isSelected}
                                                            onChange={() => handleTableToggle(table)}
                                                            onClick={(e) => e.stopPropagation()}
                                                            className="w-4 h-4 text-blue-600 rounded border-gray-300 focus:ring-blue-500"
                                                        />
                                                    </td>
                                                    <td className="p-3 text-gray-900">{table.label}</td>
                                                </tr>
                                            );
                                        })
                                    )}
                                </tbody>
                            </table>
                        </div>

                        {/* Modal Footer */}
                        <div className="px-6 py-4 border-t border-gray-200 flex justify-end gap-3">
                            <Button
                                type="button"
                                onClick={handleCancelSelection}
                                className="bg-gradient-to-r from-[#f00707] to-[#ff0101] hover:from-[#8d0101] hover:to-[#6e0202] text-white"
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmSelection}
                                className="bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:from-[#4a8ed2] hover:to-[#5aa939] text-white"
                            >
                                Confirm Selection
                            </Button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}