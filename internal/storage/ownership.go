package storage

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"path/filepath"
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

// OwnershipLease represents an OS-enforced exclusive flock keyed by the
// canonical (device, inode) of the database file itself, stored in a private
// mode-0700 lock directory separate from SQLite's own file locks.
//
// Properties:
//   - Symlink and hardlink aliases to the same database resolve to the same
//     (dev, ino) and contend on the exact same flock.
//   - Deleting a sibling diagnostic file (<dbPath>.owner.lock) does not release
//     the authoritative inode-keyed flock.
//   - A symlink planted at <dbPath>.owner.lock is rejected via O_NOFOLLOW and
//     can never truncate or overwrite the database.
//   - Process death (including SIGKILL) causes the OS kernel to release the flock.
//
// Filesystem trust boundary: assumes a single-host, non-hostile-admin Linux or
// macOS environment where DryDock controller processes honor this lock protocol.
// It does not defend against an unrestricted privileged actor unlinking/replacing
// the database file, modifying the lock directory, or bypassing advisory locks.
type OwnershipLease struct {
	mu          sync.Mutex
	lockFile    *os.File
	sidecarPath string
	dbPath      string
	dev         uint64
	ino         uint64
	ownerID     string
	sessionID   string
	active      bool
}

// AcquireControllerOwnership acquires an exclusive non-blocking flock keyed by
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

	// Resolve canonical (dev, ino) of the database file without ever writing to it.
	dev, ino, err := ensureRegularDBInode(absDB)
	if err != nil {
		return nil, err
	}

	lockPath, err := inodeLockPath(dev, ino)
	if err != nil {
		return nil, err
	}

	// Open authoritative inode-keyed lockfile without following symlinks.
	lf, err := os.OpenFile(lockPath, os.O_CREATE|os.O_RDWR|syscall.O_NOFOLLOW, 0o600)
	if err != nil {
		return nil, fmt.Errorf("open inode lockfile: %w", err)
	}

	if err := syscall.Flock(int(lf.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		_ = lf.Close()
		if errors.Is(err, syscall.EWOULDBLOCK) || errors.Is(err, syscall.EAGAIN) {
			return nil, fmt.Errorf("%w: %s", ErrControllerOwned, absDB)
		}
		return nil, fmt.Errorf("acquire ownership flock: %w", err)
	}

	sid, err := newSessionID(ownerID)
	if err != nil {
		_ = syscall.Flock(int(lf.Fd()), syscall.LOCK_UN)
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
		_ = syscall.Flock(int(lf.Fd()), syscall.LOCK_UN)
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

// probeOwnershipHeld reports whether another live controller currently holds
// the exclusive inode-keyed flock for dbPath.
func probeOwnershipHeld(dbPath string) (bool, error) {
	fi, err := os.Stat(dbPath)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return false, nil
		}
		return false, err
	}
	if !fi.Mode().IsRegular() {
		return false, fmt.Errorf("database path %q is not a regular file", dbPath)
	}
	dev, ino, ok := fileDevIno(fi)
	if !ok {
		return false, errors.New("unsupported filesystem stat metadata")
	}
	lockPath, err := inodeLockPath(dev, ino)
	if err != nil {
		return false, err
	}
	lf, err := os.OpenFile(lockPath, os.O_RDONLY|syscall.O_NOFOLLOW, 0)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return false, nil
		}
		return false, err
	}
	defer lf.Close()

	if err := syscall.Flock(int(lf.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		if errors.Is(err, syscall.EWOULDBLOCK) || errors.Is(err, syscall.EAGAIN) {
			return true, nil
		}
		return false, err
	}
	_ = syscall.Flock(int(lf.Fd()), syscall.LOCK_UN)
	return false, nil
}

func ensureRegularDBInode(absDB string) (uint64, uint64, error) {
	f, err := os.OpenFile(absDB, os.O_CREATE|os.O_RDONLY, 0o600)
	if err != nil {
		return 0, 0, fmt.Errorf("open database for inode resolution: %w", err)
	}
	defer f.Close()
	fi, err := f.Stat()
	if err != nil {
		return 0, 0, fmt.Errorf("stat database: %w", err)
	}
	if !fi.Mode().IsRegular() {
		return 0, 0, fmt.Errorf("database path %q is not a regular file", absDB)
	}
	dev, ino, ok := fileDevIno(fi)
	if !ok {
		return 0, 0, errors.New("unsupported filesystem stat metadata")
	}
	return dev, ino, nil
}

func inodeLockPath(dev, ino uint64) (string, error) {
	dir := filepath.Join(os.TempDir(), fmt.Sprintf("drydock-locks-%d", os.Getuid()))
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return "", fmt.Errorf("create lock dir: %w", err)
	}
	return filepath.Join(dir, fmt.Sprintf("dev-%d-ino-%d.lock", dev, ino)), nil
}

// Active reports whether this lease is still held and still matches the inode
// currently at dbPath.
func (l *OwnershipLease) Active(dbPath string) bool {
	if l == nil {
		return false
	}
	l.mu.Lock()
	defer l.mu.Unlock()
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

// Release unlocks and closes the ownership lockfile.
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
	var firstErr error
	if l.lockFile != nil {
		if err := syscall.Flock(int(l.lockFile.Fd()), syscall.LOCK_UN); err != nil && firstErr == nil {
			firstErr = err
		}
		if err := l.lockFile.Close(); err != nil && firstErr == nil {
			firstErr = err
		}
		l.lockFile = nil
	}
	return firstErr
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
