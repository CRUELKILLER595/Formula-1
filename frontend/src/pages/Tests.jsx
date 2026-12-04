import { useMemo, useState } from 'react';
import { TEST_CASES } from '../data/testCases';
import './Tests.css';

const STORAGE_KEY = 'trackside-qa-results-v1';
const STATUSES = ['Not run', 'Pass', 'Fail', 'Blocked'];
const STATUS_CLASS = {
    'Not run': 'not-run',
    Pass: 'pass',
    Fail: 'fail',
    Blocked: 'blocked',
};

function readSavedResults() {
    try {
        const parsed = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '{}');
        return parsed && typeof parsed === 'object' ? parsed : {};
    } catch {
        return {};
    }
}

function downloadCsv(rows) {
    const header = ['ID', 'Module', 'Title', 'Priority', 'Type', 'Status', 'Preconditions', 'Steps', 'Expected result', 'Notes'];
    const escape = (value) => `"${String(value ?? '').replace(/"/g, '""')}"`;
    const lines = [header, ...rows.map(({ test, result }) => [
        test.id, test.module, test.title, test.priority, test.type,
        result.status || 'Not run', test.preconditions || '', (test.steps || []).join(' | '), test.expected, result.notes || '',
    ])].map((line) => line.map(escape).join(','));
    const blob = new Blob([`\uFEFF${lines.join('\r\n')}`], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `trackside-test-results-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}

export default function Tests() {
    const [saved, setSaved] = useState(readSavedResults);
    const [query, setQuery] = useState('');
    const [moduleFilter, setModuleFilter] = useState('All modules');
    const [statusFilter, setStatusFilter] = useState('All statuses');
    const [priorityFilter, setPriorityFilter] = useState('All priorities');
    const [expanded, setExpanded] = useState('');

    const modules = useMemo(() => ['All modules', ...new Set(TEST_CASES.map((test) => test.module))], []);
    const visibleTests = useMemo(() => {
        const normalized = query.trim().toLowerCase();
        return TEST_CASES.filter((test) => {
            const result = saved[test.id] || {};
            const matchesQuery = !normalized || [test.id, test.module, test.title, test.expected, test.steps.join(' ')]
                .join(' ').toLowerCase().includes(normalized);
            const matchesModule = moduleFilter === 'All modules' || test.module === moduleFilter;
            const matchesStatus = statusFilter === 'All statuses' || (result.status || 'Not run') === statusFilter;
            const matchesPriority = priorityFilter === 'All priorities' || test.priority === priorityFilter;
            return matchesQuery && matchesModule && matchesStatus && matchesPriority;
        });
    }, [query, moduleFilter, statusFilter, priorityFilter, saved]);

    const counts = useMemo(() => {
        const summary = { total: TEST_CASES.length, 'Not run': 0, Pass: 0, Fail: 0, Blocked: 0 };
        TEST_CASES.forEach((test) => {
            const status = saved[test.id]?.status || 'Not run';
            summary[status] = (summary[status] || 0) + 1;
        });
        summary.complete = summary.Pass + summary.Fail + summary.Blocked;
        summary.percent = summary.total ? Math.round((summary.complete / summary.total) * 100) : 0;
        return summary;
    }, [saved]);

    function updateResult(id, patch) {
        setSaved((current) => {
            const next = { ...current, [id]: { ...(current[id] || {}), ...patch, updatedAt: new Date().toISOString() } };
            try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* Keep in-memory state if storage is blocked. */ }
            return next;
        });
    }

    function resetResults() {
        if (!window.confirm('Reset every saved test result and note on this browser?')) return;
        try { window.localStorage.removeItem(STORAGE_KEY); } catch { /* Continue with in-memory reset. */ }
        setSaved({});
    }

    return (
        <main className="qa-page">
            <header className="qa-hero">
                <div>
                    <p className="qa-eyebrow">TRACKSIDE QUALITY ASSURANCE</p>
                    <h1>Test Centre</h1>
                    <p className="qa-intro">A central checklist for validating TrackSide pages, APIs, Firestore-backed data, deployment, accessibility and responsive behaviour.</p>
                </div>
                <div className="qa-hero-actions">
                    <button type="button" className="qa-button qa-button-primary" onClick={() => downloadCsv(TEST_CASES.map((test) => ({ test, result: saved[test.id] || {} })))}>
                        Export results CSV
                    </button>
                    <button type="button" className="qa-button qa-button-quiet" onClick={resetResults}>Reset results</button>
                </div>
            </header>

            <section className="qa-summary-grid" aria-label="Test progress summary">
                <article className="qa-summary-card"><span>Total test cases</span><strong>{counts.total}</strong></article>
                <article className="qa-summary-card qa-summary-pass"><span>Passed</span><strong>{counts.Pass}</strong></article>
                <article className="qa-summary-card qa-summary-fail"><span>Failed</span><strong>{counts.Fail}</strong></article>
                <article className="qa-summary-card"><span>Blocked</span><strong>{counts.Blocked}</strong></article>
                <article className="qa-summary-card"><span>Not run</span><strong>{counts['Not run']}</strong></article>
            </section>

            <section className="qa-progress-panel" aria-label="Test execution progress">
                <div className="qa-progress-label"><span>Execution progress</span><strong>{counts.percent}%</strong></div>
                <div className="qa-progress-track"><span style={{ width: `${counts.percent}%` }} /></div>
                <p>{counts.complete} of {counts.total} cases have a recorded result on this browser.</p>
            </section>

            <section className="qa-controls" aria-label="Filter test cases">
                <label className="qa-search-label">
                    <span>Search</span>
                    <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search ID, page, feature or expected result..." />
                </label>
                <label><span>Module</span><select value={moduleFilter} onChange={(event) => setModuleFilter(event.target.value)}>{modules.map((module) => <option key={module}>{module}</option>)}</select></label>
                <label><span>Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>{['All statuses', ...STATUSES].map((status) => <option key={status}>{status}</option>)}</select></label>
                <label><span>Priority</span><select value={priorityFilter} onChange={(event) => setPriorityFilter(event.target.value)}>{['All priorities', 'Critical', 'High', 'Medium', 'Low'].map((priority) => <option key={priority}>{priority}</option>)}</select></label>
            </section>

            <div className="qa-list-heading">
                <div><h2>Test cases</h2><p>Showing {visibleTests.length} of {TEST_CASES.length}</p></div>
                <span className="qa-storage-note">Results and notes are saved in this browser only.</span>
            </div>

            <section className="qa-test-list">
                {visibleTests.map((test) => {
                    const result = saved[test.id] || {};
                    const isExpanded = expanded === test.id;
                    return (
                        <article className={`qa-test-card ${isExpanded ? 'is-expanded' : ''}`} key={test.id}>
                            <button type="button" className="qa-test-summary" onClick={() => setExpanded(isExpanded ? '' : test.id)} aria-expanded={isExpanded}>
                                <span className="qa-test-id">{test.id}</span>
                                <span className="qa-test-main"><strong>{test.title}</strong><small>{test.module} · {test.type}</small></span>
                                <span className={`qa-priority qa-priority-${String(test.priority).toLowerCase()}`}>{test.priority}</span>
                                <span className={`qa-status qa-status-${STATUS_CLASS[result.status || 'Not run']}`}>{result.status || 'Not run'}</span>
                                <span className="qa-chevron" aria-hidden="true">{isExpanded ? '−' : '+'}</span>
                            </button>
                            {isExpanded && (
                                <div className="qa-test-details">
                                    <div className="qa-detail-block"><h3>Preconditions</h3><p>{test.preconditions || 'No special preconditions.'}</p></div>
                                    <div className="qa-detail-block"><h3>Steps</h3><ol>{test.steps.map((step, index) => <li key={`${test.id}-${index}`}>{step}</li>)}</ol></div>
                                    <div className="qa-detail-block"><h3>Expected result</h3><p>{test.expected}</p></div>
                                    <div className="qa-result-controls">
                                        <label><span>Execution result</span><select value={result.status || 'Not run'} onChange={(event) => updateResult(test.id, { status: event.target.value })}>{STATUSES.map((status) => <option key={status}>{status}</option>)}</select></label>
                                        <label className="qa-notes"><span>Tester notes / defect reference</span><textarea rows="2" value={result.notes || ''} onChange={(event) => updateResult(test.id, { notes: event.target.value })} placeholder="Record actual behaviour, browser/device, console error or issue link..." /></label>
                                    </div>
                                </div>
                            )}
                        </article>
                    );
                })}
                {!visibleTests.length && <div className="qa-empty-state">No test cases match those filters.</div>}
            </section>
            <footer className="qa-footer">Test catalogue v1 · Based on TrackSide routes and the 4 December 2026 Firestore export. Manual execution is still required; this page does not automatically certify test results.</footer>
        </main>
    );
}
