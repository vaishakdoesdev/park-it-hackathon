import React, { useState, useEffect, useCallback } from 'react';
import { useOwner } from '../context/OwnerContext';
import { ownerApi } from '../services/ownerApi';
import EarningsSummary from '../components/transactions/EarningsSummary';
import TransactionFilters from '../components/transactions/TransactionFilters';
import TransactionsTable from '../components/transactions/TransactionsTable';
import BookingSidePanel from '../components/transactions/BookingSidePanel';

function currentMonthValue() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

export default function TransactionHistoryPage() {
  const { activeFacilityId, spaces, showToast } = useOwner();

  const [selectedMonth, setSelectedMonth] = useState(currentMonthValue);
  const [earnings, setEarnings] = useState(null);
  const [loadingEarnings, setLoadingEarnings] = useState(true);

  const [filters, setFilters] = useState({
    search: '',
    dateFrom: '',
    dateTo: '',
    paymentStatus: '',
    bookingStatus: '',
    spaceId: '',
  });

  const [transactions, setTransactions] = useState([]);
  const [loadingTx, setLoadingTx] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [selectedBooking, setSelectedBooking] = useState(null);

  const fetchData = useCallback(async () => {
    setLoadingEarnings(true);
    setLoadingTx(true);

    try {
      const [earningsRes, txRes] = await Promise.all([
        ownerApi.getMonthlyEarnings(activeFacilityId, selectedMonth).catch(() => null),
        ownerApi.getTransactions(activeFacilityId, { ...filters, month: selectedMonth }).catch(() => ({ transactions: [] })),
      ]);

      setEarnings(earningsRes);
      const list = Array.isArray(txRes) ? txRes : txRes?.transactions || txRes?.items || [];
      setTransactions(list);
    } finally {
      setLoadingEarnings(false);
      setLoadingTx(false);
    }
  }, [activeFacilityId, selectedMonth, filters]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleFilterChange = (key, value) => {
    setPage(1);
    setFilters((prev) => ({ ...prev, [key]: value }));
  };

  const handleClearFilter = (key) => {
    setPage(1);
    setFilters((prev) => ({ ...prev, [key]: '' }));
  };

  const handleExportCsv = () => {
    if (!transactions.length) {
      showToast('No transactions to export.', 'info');
      return;
    }
    const headers = [
      'Booking ID',
      'Driver',
      'Contact',
      'Space',
      'Date',
      'Start',
      'End',
      'Duration',
      'Amount',
      'Payment Status',
      'Booking Status',
    ];
    const rows = transactions.map((tx) => [
      tx.booking_id || tx.id || '',
      tx.driver_name || '',
      tx.driver_email || tx.driver_phone || '',
      tx.space_id || tx.slot_id || '',
      tx.booking_date || '',
      tx.start_time || '',
      tx.end_time || '',
      tx.duration || '',
      tx.amount ?? 0,
      tx.payment_status || '',
      tx.booking_status || '',
    ]);

    const csv = [headers, ...rows]
      .map((r) => r.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n');

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `parkit-transactions-${selectedMonth}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Transactions exported to CSV.', 'success');
  };

  const totalPages = Math.max(1, Math.ceil(transactions.length / pageSize));
  const pagedTransactions = transactions.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-6">
      <EarningsSummary
        earnings={earnings}
        loading={loadingEarnings}
        selectedMonth={selectedMonth}
        onMonthChange={setSelectedMonth}
      />

      <TransactionFilters
        filters={filters}
        onChange={handleFilterChange}
        onClearFilter={handleClearFilter}
        spaces={spaces}
        onExportCsv={handleExportCsv}
      />

      <TransactionsTable
        transactions={pagedTransactions}
        loading={loadingTx}
        page={page}
        totalPages={totalPages}
        onPageChange={setPage}
        onSelectBooking={(tx) => setSelectedBooking(tx)}
      />

      <BookingSidePanel
        booking={selectedBooking}
        onClose={() => setSelectedBooking(null)}
      />
    </div>
  );
}
