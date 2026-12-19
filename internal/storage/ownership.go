package storage

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"sync"
	"syscall"
	"time"
)

var (
	// ErrControllerOwned indicates another live controller holds exclusive ownership.
	ErrControllerOwned = errors.New("database is exclusively owned by another live controller")
	// ErrOwnershipRequired indicates recovery or controller-owned mutation was attempted without an active ownership lease.
	ErrOwnershipRequired = errors.New("exclusive controller ownership lease is required")
	// ErrLiveWorkActive indicates a live controller session attempted startup recovery on its own active work.
	ErrLiveWorkActive = errors.New("cannot run startup recovery on active work owned by the current live controller session")
)

// OwnershipLease holds a nonblocking open-file-description (OFD) lock on
// byte zero of the database inode. This advisory lock changes no bytes, even
// on an empty file. SQLite's main-file locking range starts at 0x40000000.
// Closing a different descriptor cannot release this ownership lock.
//
// Properties:
//   - Symlink and hardlink aliases to the same database resolve to the same
//     (dev, ino) and contend on the exact same lock.
//   - Deleting a sibling diagnostic file (<dbPath>.owner.lock) does not release
//     the authoritative inode-keyed lock.
//   - A symlink planted at <dbPath>.owner.lock is rejected via O_NOFOLLOW and
//     can never truncate or overwrite the database.
//   - Process death (including SIGKILL) causes the OS kernel to release the lock.
//
// Filesystem trust boundary: assumes a single-host, non-hostile-admin Linux or
// macOS environment where DryDock controller processes honor this lock protocol.
// It does not defend against an unrestricted privileged actor unlinking/replacing
// the database file or bypassing advisory locks.
type OwnershipLease struct {
	mu          sync.RWMutex
	lockFile    *os.File
	sidecarPath string
	dbPath      string
	dev         uint64
	ino         uint64
	ownerID     string
	sessionID   string
	active      bool
}

// AcquireControllerOwnership acquires an exclusive non-blocking lock keyed by
// the database file's canonical (dev, ino). Fails closed with ErrControllerOwned
// if another live controller owns the database via any path alias.
func AcquireControllerOwnership(dbPath, ownerID string) (*OwnershipLease, error) {
	if ownerID == "" {
		return nil, errors.New("ownerID must be non-empty")
	}
	absDB, err := filepath.Abs(dbPath)
	if err != nil {
		return nil, fmt.Errorf("resolve db path: %w", err)
	}

	// Refuse a planted symlink at the sibling diagnostic path before touching anything.
	sidecarPath := absDB + ".owner.lock"
	if lfi, err := os.Lstat(sidecarPath); err == nil {
		if lfi.Mode()&os.ModeSymlink != 0 {
			return nil, fmt.Errorf("refusing to follow symlink at %s", sidecarPath)
		}
	}

	// Keep the descriptor used to identify the database for the full lease.
	// No path-based sidecar can represent all hard-link aliases.
	lf, err := os.OpenFile(absDB, os.O_CREATE|os.O_RDWR|syscall.O_NONBLOCK, 0o600)
	if err != nil {
		return nil, fmt.Errorf("open ownership target: %w", err)
	}
	fi, err := lf.Stat()
	if err != nil {
		lf.Close()
		return nil, err
	}
	dev, ino, ok := fileDevIno(fi)
	if !ok || !fi.Mode().IsRegular() {
		lf.Close()
		return nil, errors.New("ownership requires a regular database inode")
	}
	held, err := databaseLock(lf, true)
	if err != nil || held {
		lf.Close()
		if err != nil {
			return nil, err
		}
		return nil, fmt.Errorf("%w: %s", ErrControllerOwned, absDB)
	}

	sid, err := newSessionID(ownerID)
	if err != nil {
		_ = lf.Close()
		return nil, err
	}

	// Write non-authoritative diagnostic sidecar using O_NOFOLLOW so a planted
	// symlink can never truncate or corrupt any target file.
	if sf, err := os.OpenFile(sidecarPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC|syscall.O_NOFOLLOW, 0o600); err == nil {
		_, _ = fmt.Fprintf(sf, "owner_id=%s\nsession_id=%s\npid=%d\nacquired_at=%s\n",
			ownerID, sid, os.Getpid(), time.Now().UTC().Format(time.RFC3339Nano))
		_ = sf.Close()
	} else if errors.Is(err, syscall.ELOOP) {
		_ = lf.Close()
		return nil, fmt.Errorf("refusing to follow symlink at %s: %w", sidecarPath, err)
	}

	return &OwnershipLease{
		lockFile:    lf,
		sidecarPath: sidecarPath,
		dbPath:      absDB,
		dev:         dev,
		ino:         ino,
		ownerID:     ownerID,
		sessionID:   sid,
		active:      true,
	}, nil
}

// probeOwnershipHeld queries the same byte as acquisition without taking a
// competing lock. It is diagnostic only and never grants mutation authority.
func probeOwnershipHeld(dbPath string) (bool, error) {
	f, err := os.OpenFile(dbPath, os.O_RDONLY|syscall.O_NONBLOCK, 0)
	if errors.Is(err, os.ErrNotExist) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	defer f.Close()
	fi, err := f.Stat()
	if err != nil {
		return false, err
	}
	if !fi.Mode().IsRegular() {
		return false, errors.New("expected regular database file")
	}
	return databaseLock(f, false)
}

// databaseLock reports contention. With acquire=true, a false result and nil
// error mean f owns the lock. Never fall back to process-scoped F_SETLK:
// two independent stores in one process must also exclude each other.
func databaseLock(f *os.File, acquire bool) (bool, error) {
	// F_OFD_GETLK and F_OFD_SETLK from the platform fcntl headers.
	// The frozen Go syscall package lacks these names on amd64 and arm64.
	var get, set int
	switch runtime.GOOS {
	case "darwin":
		get, set = 92, 90
	case "linux":
		get, set = 36, 37
	default:
		return false, errors.New("unsupported ownership lock platform")
	}
	cmd := get
	if acquire {
		cmd = set
	}
	lk := syscall.Flock_t{Type: syscall.F_WRLCK, Whence: 0, Start: 0, Len: 1}
	err := syscall.FcntlFlock(f.Fd(), cmd, &lk)
	runtime.KeepAlive(f)
	if err != nil {
		if acquire && (errors.Is(err, syscall.EAGAIN) || errors.Is(err, syscall.EACCES)) {
			return true, nil
		}
		return false, fmt.Errorf("database ownership lock: %w", err)
	}
	return !acquire && lk.Type != syscall.F_UNLCK, nil
}

// Active reports whether this lease is still held and still matches the inode
// currently at dbPath.
func (l *OwnershipLease) Active(dbPath string) bool {
	if l == nil {
		return false
	}
	l.mu.RLock()
	defer l.mu.RUnlock()
	return l.activeForPath(dbPath)
}

func (l *OwnershipLease) beginMutation(dbPath string) (func(), error) {
	if l == nil {
		return nil, ErrOwnershipRequired
	}
	l.mu.RLock()
	if !l.activeForPath(dbPath) {
		l.mu.RUnlock()
		return nil, ErrOwnershipRequired
	}
	return l.mu.RUnlock, nil
}

func (l *OwnershipLease) activeForPath(dbPath string) bool {
	if !l.active || l.lockFile == nil {
		return false
	}
	fi, err := os.Stat(dbPath)
	if err != nil {
		return false
	}
	dev, ino, ok := fileDevIno(fi)
	if !ok {
		return false
	}
	return dev == l.dev && ino == l.ino
}

// OwnerID returns the operator/controller identifier recorded on this lease.
func (l *OwnershipLease) OwnerID() string {
	if l == nil {
		return ""
	}
	return l.ownerID
}

// SessionID returns the unique per-acquisition session identifier used to
// distinguish live work owned by this controller from prior crashed sessions.
func (l *OwnershipLease) SessionID() string {
	if l == nil {
		return ""
	}
	return l.sessionID
}

// Release waits for guarded mutations to resolve before unlocking and closing
// the ownership lockfile.
func (l *OwnershipLease) Release() error {
	if l == nil {
		return nil
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if !l.active {
		return nil
	}
	l.active = false
	// Closing the lease descriptor drops its OFD lock, as does process exit.
	err := l.lockFile.Close()
	l.lockFile = nil
	return err
}

func fileDevIno(fi os.FileInfo) (uint64, uint64, bool) {
	st, ok := fi.Sys().(*syscall.Stat_t)
	if !ok || st == nil {
		return 0, 0, false
	}
	return uint64(st.Dev), uint64(st.Ino), true
}

func newSessionID(ownerID string) (string, error) {
	var buf [16]byte
	if _, err := rand.Read(buf[:]); err != nil {
		return "", fmt.Errorf("generate session id: %w", err)
	}
	return ownerID + ":" + hex.EncodeToString(buf[:]), nil
}
