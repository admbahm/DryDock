package storage

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"errors"
	"fmt"
	"io"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	_ "modernc.org/sqlite"
)

const (
	// RequiredBusyTimeoutMS is the bounded busy timeout enforced on every connection.
	RequiredBusyTimeoutMS = 1000
)

// DBInfo records the observed SQLite runtime version and verified durability pragmas.
type DBInfo struct {
	SQLiteVersion     string
	JournalMode       string
	Synchronous       int
	ForeignKeys       int
	RecursiveTriggers int
	BusyTimeoutMS     int
	SchemaVersion     int
	ReadOnly          bool
}

// FaultHook is a test-only seam invoked at named SQL transaction boundaries.
type FaultHook func(point string) error

// Store owns a serialized SQLite handle. Opening a Store never triggers crash
// recovery automatically. Unleased stores are read-only observers.
type Store struct {
	db        *sql.DB
	dbPath    string
	info      DBInfo
	readOnly  bool
	lease     *OwnershipLease
	ownsLease bool
	sessionID string

	faultMu   sync.RWMutex
	faultHook FaultHook
}

// OpenOwned acquires exclusive controller ownership on dbPath and opens a
// writable Store fenced by that lease. It is the only open path that creates
// or initializes a ledger. Fails closed with ErrControllerOwned if another
// live controller owns the database.
func OpenOwned(ctx context.Context, dbPath, ownerID string) (*Store, error) {
	if strings.TrimSpace(dbPath) == "" || dbPath == ":memory:" || strings.HasPrefix(dbPath, "file::memory:") {
		return nil, errors.New("storage requires a local filesystem path (in-memory databases cannot verify WAL durability)")
	}
	if err := preflightSchema(ctx, dbPath); err != nil {
		return nil, err
	}
	lease, err := AcquireControllerOwnership(dbPath, ownerID)
	if err != nil {
		return nil, err
	}
	s, err := openInternal(ctx, dbPath, false, lease, true)
	if err != nil {
		_ = lease.Release()
		return nil, err
	}
	return s, nil
}

// OpenReadOnly opens an existing compatible database for read-only observation.
// It never creates or initializes a database. All mutating operations and
// recovery fail closed with ErrOwnershipRequired.
func OpenReadOnly(ctx context.Context, dbPath string) (*Store, error) {
	return openObserver(ctx, dbPath, nil)
}

// Open opens an existing compatible SQLite database at dbPath as a read-only
// observer. Creation and initialization require OpenOwned.
func Open(ctx context.Context, dbPath string) (*Store, error) {
	return openObserver(ctx, dbPath, nil)
}

func openInternal(ctx context.Context, dbPath string, readOnly bool, lease *OwnershipLease, ownsLease bool) (*Store, error) {
	return openInternalWithHook(ctx, dbPath, readOnly, lease, ownsLease, nil)
}

// openObserver's optional barrier is a deterministic test seam between schema
// preflight and SQLite connection setup; production callers pass nil.
func openObserver(ctx context.Context, dbPath string, beforeConnect func()) (*Store, error) {
	return openInternalWithHook(ctx, dbPath, true, nil, false, beforeConnect)
}

func openInternalWithHook(ctx context.Context, dbPath string, readOnly bool, lease *OwnershipLease, ownsLease bool, beforeConnect func()) (*Store, error) {
	if strings.TrimSpace(dbPath) == "" || dbPath == ":memory:" || strings.HasPrefix(dbPath, "file::memory:") {
		return nil, errors.New("storage requires a local filesystem path (in-memory databases cannot verify WAL durability)")
	}
	absPath, err := filepath.Abs(dbPath)
	if err != nil {
		return nil, fmt.Errorf("resolve db path: %w", err)
	}

	if !ownsLease {
		if err := preflightSchema(ctx, absPath); err != nil {
			return nil, err
		}
	}
	if beforeConnect != nil {
		beforeConnect()
	}
	dsn := buildDSN(absPath)
	if readOnly {
		dsn = buildReadOnlyDSN(absPath)
	} else if lease == nil || !lease.Active(absPath) {
		return nil, ErrOwnershipRequired
	}
	db, err := sql.Open("sqlite", dsn)
	if err != nil {
		return nil, fmt.Errorf("open sqlite: %w", err)
	}
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)

	info, err := configureAndVerifyConnection(ctx, db, readOnly)
	if err != nil {
		_ = db.Close()
		return nil, err
	}

	session, err := newSessionID("store")
	if err != nil {
		db.Close()
		return nil, err
	}
	s := &Store{sessionID: session,
		db:        db,
		dbPath:    absPath,
		info:      info,
		readOnly:  readOnly,
		lease:     lease,
		ownsLease: ownsLease,
	}

	ver, err := s.ensureSchema(ctx)
	if err != nil {
		_ = db.Close()
		return nil, err
	}
	s.info.SchemaVersion = ver
	return s, nil
}

func buildDSN(absPath string) string {
	q := url.Values{}
	q.Add("_pragma", fmt.Sprintf("busy_timeout(%d)", RequiredBusyTimeoutMS))
	q.Add("_pragma", "foreign_keys(ON)")
	q.Add("_pragma", "recursive_triggers(ON)")
	q.Add("_pragma", "journal_mode(WAL)")
	q.Add("_pragma", "synchronous(FULL)")
	return (&url.URL{Scheme: "file", Path: absPath, RawQuery: q.Encode()}).String()
}

func buildReadOnlyDSN(absPath string) string {
	q := url.Values{}
	q.Set("mode", "ro")
	q.Add("_pragma", fmt.Sprintf("busy_timeout(%d)", RequiredBusyTimeoutMS))
	q.Add("_pragma", "foreign_keys(ON)")
	q.Add("_pragma", "recursive_triggers(ON)")
	return (&url.URL{Scheme: "file", Path: absPath, RawQuery: q.Encode()}).String()
}

func configureAndVerifyConnection(ctx context.Context, db *sql.DB, readOnly bool) (DBInfo, error) {
	var info DBInfo
	info.ReadOnly = readOnly
	conn, err := db.Conn(ctx)
	if err != nil {
		return info, fmt.Errorf("acquire sqlite connection: %w", err)
	}
	defer conn.Close()

	if _, err := conn.ExecContext(ctx, fmt.Sprintf("PRAGMA busy_timeout = %d", RequiredBusyTimeoutMS)); err != nil {
		return info, fmt.Errorf("set busy_timeout: %w", err)
	}
	if _, err := conn.ExecContext(ctx, "PRAGMA foreign_keys = ON"); err != nil {
		return info, fmt.Errorf("set foreign_keys: %w", err)
	}
	if _, err := conn.ExecContext(ctx, "PRAGMA recursive_triggers = ON"); err != nil {
		return info, fmt.Errorf("set recursive_triggers: %w", err)
	}
	if !readOnly {
		if _, err := conn.ExecContext(ctx, "PRAGMA journal_mode = WAL"); err != nil {
			return info, fmt.Errorf("set journal_mode: %w", err)
		}
		if _, err := conn.ExecContext(ctx, "PRAGMA synchronous = FULL"); err != nil {
			return info, fmt.Errorf("set synchronous: %w", err)
		}
	} else {
		if _, err := conn.ExecContext(ctx, "PRAGMA query_only = ON"); err != nil {
			return info, fmt.Errorf("set query_only: %w", err)
		}
	}

	if err := conn.QueryRowContext(ctx, "SELECT sqlite_version()").Scan(&info.SQLiteVersion); err != nil {
		return info, fmt.Errorf("query sqlite_version: %w", err)
	}
	if err := conn.QueryRowContext(ctx, "PRAGMA journal_mode").Scan(&info.JournalMode); err != nil {
		return info, fmt.Errorf("verify journal_mode: %w", err)
	}
	if err := conn.QueryRowContext(ctx, "PRAGMA synchronous").Scan(&info.Synchronous); err != nil {
		return info, fmt.Errorf("verify synchronous: %w", err)
	}
	if err := conn.QueryRowContext(ctx, "PRAGMA foreign_keys").Scan(&info.ForeignKeys); err != nil {
		return info, fmt.Errorf("verify foreign_keys: %w", err)
	}
	if err := conn.QueryRowContext(ctx, "PRAGMA recursive_triggers").Scan(&info.RecursiveTriggers); err != nil {
		return info, fmt.Errorf("verify recursive_triggers: %w", err)
	}
	if err := conn.QueryRowContext(ctx, "PRAGMA busy_timeout").Scan(&info.BusyTimeoutMS); err != nil {
		return info, fmt.Errorf("verify busy_timeout: %w", err)
	}

	if !strings.EqualFold(info.JournalMode, "wal") {
		return info, fmt.Errorf("unsupported journal_mode %q (want wal)", info.JournalMode)
	}
	if info.Synchronous != 2 {
		return info, fmt.Errorf("unsupported synchronous level %d (want 2/FULL)", info.Synchronous)
	}
	if info.ForeignKeys != 1 {
		return info, fmt.Errorf("foreign_keys not enabled (got %d)", info.ForeignKeys)
	}
	if info.RecursiveTriggers != 1 {
		return info, fmt.Errorf("recursive_triggers not enabled (got %d)", info.RecursiveTriggers)
	}
	if info.BusyTimeoutMS != RequiredBusyTimeoutMS {
		return info, fmt.Errorf("unexpected busy_timeout %d (want %d)", info.BusyTimeoutMS, RequiredBusyTimeoutMS)
	}
	return info, nil
}

func (s *Store) ensureSchema(ctx context.Context) (int, error) {
	if s.readOnly {
		conn, err := s.db.Conn(ctx)
		if err != nil {
			return 0, err
		}
		defer conn.Close()
		return verifyExistingSchemaV2(ctx, conn)
	}

	var version int
	err := s.withImmediateTx(ctx, func(conn *sql.Conn) error {
		var hasMigrations int
		if err := conn.QueryRowContext(ctx,
			`SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'`,
		).Scan(&hasMigrations); err != nil {
			return fmt.Errorf("check schema_migrations: %w", err)
		}

		if hasMigrations == 0 {
			var tableCount int
			if err := conn.QueryRowContext(ctx,
				`SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'`,
			).Scan(&tableCount); err != nil {
				return fmt.Errorf("check existing tables: %w", err)
			}
			if tableCount > 0 {
				return errors.New("unrecognized database schema without schema_migrations table")
			}
			if _, err := conn.ExecContext(ctx, schemaV2SQL); err != nil {
				return fmt.Errorf("apply schema v2: %w", err)
			}
			if _, err := conn.ExecContext(ctx,
				`INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)`,
				CurrentSchemaVersion, time.Now().UTC().Format(time.RFC3339Nano),
			); err != nil {
				return fmt.Errorf("record schema v2: %w", err)
			}
			version = CurrentSchemaVersion
			return nil
		}

		ver, err := verifyExistingSchemaV2(ctx, conn)
		if err != nil {
			return err
		}
		version = ver
		return nil
	})
	return version, err
}

// verifyExistingSchemaV2 verifies both the recorded schema_migrations version
// AND the actual presence of all required tables, constraints/indexes, and
// immutability triggers. Fails closed on incomplete or tampered schemas.
func verifyExistingSchemaV2(ctx context.Context, conn *sql.Conn) (int, error) {
	var hasMigrations int
	if err := conn.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'`,
	).Scan(&hasMigrations); err != nil {
		return 0, fmt.Errorf("check schema_migrations: %w", err)
	}
	if hasMigrations == 0 {
		return 0, errors.New("missing schema_migrations table")
	}

	var maxVer sql.NullInt64
	if err := conn.QueryRowContext(ctx, `SELECT MAX(version) FROM schema_migrations`).Scan(&maxVer); err != nil {
		return 0, fmt.Errorf("read schema version: %w", err)
	}
	if !maxVer.Valid || maxVer.Int64 != CurrentSchemaVersion {
		return 0, fmt.Errorf("unsupported schema version %v (supported: %d)", maxVer.Int64, CurrentSchemaVersion)
	}

	for _, tbl := range requiredTablesV2 {
		var cnt int
		if err := conn.QueryRowContext(ctx,
			`SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = ?`, tbl,
		).Scan(&cnt); err != nil {
			return 0, fmt.Errorf("verify table %s: %w", tbl, err)
		}
		if cnt != 1 {
			return 0, fmt.Errorf("incomplete schema v2: missing required table %q", tbl)
		}
	}
	for _, idx := range requiredIndexesV2 {
		var cnt int
		if err := conn.QueryRowContext(ctx,
			`SELECT COUNT(*) FROM sqlite_master WHERE type = 'index' AND name = ?`, idx,
		).Scan(&cnt); err != nil {
			return 0, fmt.Errorf("verify index %s: %w", idx, err)
		}
		if cnt != 1 {
			return 0, fmt.Errorf("incomplete schema v2: missing required index %q", idx)
		}
	}
	for _, trg := range requiredTriggersV2 {
		var cnt int
		if err := conn.QueryRowContext(ctx,
			`SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND name = ?`, trg,
		).Scan(&cnt); err != nil {
			return 0, fmt.Errorf("verify trigger %s: %w", trg, err)
		}
		if cnt != 1 {
			return 0, fmt.Errorf("incomplete schema v2: missing required immutability trigger %q", trg)
		}
	}
	// A version label alone cannot establish compatibility with the v2 bindings.
	for _, query := range []string{"SELECT state_version,candidate_digest FROM operation_intents LIMIT 0", "SELECT inspection_json FROM operation_completions LIMIT 0"} {
		rows, err := conn.QueryContext(ctx, query)
		if err != nil {
			return 0, err
		}
		if err = rows.Close(); err != nil {
			return 0, err
		}
	}
	return CurrentSchemaVersion, nil
}

// Close closes the underlying database handle and releases the ownership lease
// if this Store owns it. Closing the database first lets active transactions
// resolve before lease release can transfer authority.
func (s *Store) Close() error {
	var firstErr error
	if s.db != nil {
		if err := s.db.Close(); err != nil && firstErr == nil {
			firstErr = err
		}
	}
	if s.ownsLease && s.lease != nil {
		if err := s.lease.Release(); err != nil && firstErr == nil {
			firstErr = err
		}
	}
	return firstErr
}

// Lease returns the ownership lease bound to this Store, if any.
func (s *Store) Lease() *OwnershipLease {
	return s.lease
}

// IsReadOnly reports whether this Store is fenced to read-only observer mode.
func (s *Store) IsReadOnly() bool {
	return s.readOnly
}

// Info returns the verified SQLite version, pragmas and schema version.
func (s *Store) Info() DBInfo {
	return s.info
}

// DBPath returns the canonical local path of the database file.
func (s *Store) DBPath() string {
	return s.dbPath
}

// SetFaultHook configures a test fault-injection hook invoked at SQL boundaries.
func (s *Store) SetFaultHook(fn FaultHook) {
	s.faultMu.Lock()
	defer s.faultMu.Unlock()
	s.faultHook = fn
}

func (s *Store) injectFault(point string) error {
	s.faultMu.RLock()
	fn := s.faultHook
	s.faultMu.RUnlock()
	if fn != nil {
		return fn(point)
	}
	return nil
}

func (s *Store) beginMutation() (func(), error) {
	if s.readOnly || s.lease == nil {
		return nil, ErrOwnershipRequired
	}
	return s.lease.beginMutation(s.dbPath)
}

func (s *Store) ownerSessionID() string {
	if s.lease != nil {
		return s.lease.SessionID()
	}
	return s.sessionID
}

// withImmediateTx holds the store's exclusive ownership guard through fn and
// transaction resolution, using one pinned *sql.Conn so SQLite acquires its
// write lock up front without deferred-lock upgrade races.
func (s *Store) withImmediateTx(ctx context.Context, fn func(conn *sql.Conn) error) error {
	release, err := s.beginMutation()
	if err != nil {
		return err
	}
	defer release()
	conn, err := s.db.Conn(ctx)
	if err != nil {
		return fmt.Errorf("acquire connection: %w", err)
	}
	defer conn.Close()

	if _, err := conn.ExecContext(ctx, "BEGIN IMMEDIATE"); err != nil {
		return rollbackImmediateTx(conn, fmt.Errorf("begin immediate: %w", err))
	}

	if err := fn(conn); err != nil {
		return rollbackImmediateTx(conn, err)
	}

	if err := s.injectFault("before_commit"); err != nil {
		return rollbackImmediateTx(conn, err)
	}

	if _, err := conn.ExecContext(ctx, "COMMIT"); err != nil {
		return rollbackImmediateTx(conn, fmt.Errorf("commit transaction: %w", err))
	}
	return nil
}

func rollbackImmediateTx(conn *sql.Conn, cause error) error {
	if _, err := conn.ExecContext(context.Background(), "ROLLBACK"); err != nil {
		// A failed SQL rollback must not return a possibly transactional
		// connection to the pool after the ownership guard is released.
		discardErr := conn.Raw(func(any) error { return driver.ErrBadConn })
		if discardErr != nil && !errors.Is(discardErr, driver.ErrBadConn) {
			err = errors.Join(err, fmt.Errorf("discard unresolved transaction connection: %w", discardErr))
		}
		return errors.Join(cause, fmt.Errorf("rollback transaction: %w", err))
	}
	return cause
}

// CheckIntegrity runs PRAGMA integrity_check and PRAGMA foreign_key_check.
func (s *Store) CheckIntegrity(ctx context.Context) error {
	var ic string
	if err := s.db.QueryRowContext(ctx, "PRAGMA integrity_check").Scan(&ic); err != nil {
		return fmt.Errorf("integrity_check query: %w", err)
	}
	if ic != "ok" {
		return fmt.Errorf("sqlite integrity_check failed: %s", ic)
	}

	rows, err := s.db.QueryContext(ctx, "PRAGMA foreign_key_check")
	if err != nil {
		return fmt.Errorf("foreign_key_check query: %w", err)
	}
	defer rows.Close()
	if rows.Next() {
		var tbl, parent string
		var rowid, fkid sql.NullInt64
		_ = rows.Scan(&tbl, &rowid, &parent, &fkid)
		return fmt.Errorf("sqlite foreign_key_check violation in table %q (parent %q)", tbl, parent)
	}
	return rows.Err()
}

// Validate on a private disposable copy before any SQLite connection, WAL
// configuration or ownership diagnostic can write to an unsupported ledger.
// Include pending WAL frames. This is a rejection check, never a backup.
func preflightSchema(ctx context.Context, path string) error {
	// Resolve the same file SQLite uses for locating WAL sidecars.
	path, err := filepath.Abs(path)
	if err != nil {
		return err
	}
	info, err := os.Stat(path)
	if err != nil && !os.IsNotExist(err) {
		return err
	}
	if info != nil && !info.Mode().IsRegular() {
		return errors.New("expected regular SQLite file")
	}
	if info != nil {
		path, err = filepath.EvalSymlinks(path)
		if err != nil {
			return err
		}
	} else if _, err = os.Lstat(path); !os.IsNotExist(err) {
		return errors.New("cannot establish database target")
	}
	empty := info == nil || info.Size() == 0
	if _, err := os.Lstat(path + "-journal"); !os.IsNotExist(err) {
		return errors.New("rollback journal present: cannot establish schema safely")
	}
	if empty {
		for _, suffix := range []string{"-wal", "-shm"} {
			if _, err := os.Lstat(path + suffix); !os.IsNotExist(err) {
				return errors.New("orphan SQLite sidecar")
			}
		}
		return nil
	}
	dir, err := os.MkdirTemp("", "drydock-schema-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(dir)
	tmp := filepath.Join(dir, "check.db")
	for _, suffix := range []string{"", "-wal"} {
		src, err := os.Open(path + suffix)
		if suffix != "" && os.IsNotExist(err) {
			continue
		}
		if err != nil {
			return err
		}
		defer src.Close()
		dst, err := os.OpenFile(tmp+suffix, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
		if err != nil {
			return err
		}
		_, err = io.Copy(dst, src)
		closeErr := dst.Close()
		if err != nil {
			return err
		}
		if closeErr != nil {
			return closeErr
		}
	}
	db, err := sql.Open("sqlite", tmp)
	if err != nil {
		return err
	}
	defer db.Close()
	conn, err := db.Conn(ctx)
	if err != nil {
		return err
	}
	defer conn.Close()
	_, err = verifyExistingSchemaV2(ctx, conn)
	return err
}
