package storage

import (
	"bufio"
	"bytes"
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"
)

func ownershipTestExecutable(t *testing.T) string {
	t.Helper()
	exe, err := os.Executable()
	if err != nil || !filepath.IsAbs(exe) {
		t.Fatalf("test executable path is not absolute: %q %v", exe, err)
	}
	return exe
}

// The parent supplies a disposable directory as cwd. Signal readiness only
// once a writable store is live, then hold the lease until the parent acts.
func TestOwnershipHolderProcess(t *testing.T) {
	if os.Getenv("DRYDOCK_TEST_Q01_HOLDER") == "" {
		return
	}
	cwd, err := os.Getwd()
	if err != nil || cwd != os.Getenv("DRYDOCK_TEST_Q01_HOLDER") {
		t.Fatal("expected isolated holder directory")
	}
	ctx := t.Context()
	s, err := OpenOwned(ctx, "ledger.db", "holder")
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	if !s.Lease().Active("ledger.db") || s.IsReadOnly() {
		t.Fatal("not a writable owner")
	}
	if err := s.CheckIntegrity(ctx); err != nil {
		t.Fatal(err)
	}
	fmt.Println("ready")
	if !bufio.NewScanner(os.Stdin).Scan() {
		t.Fatal("lost parent")
	}
	if err := s.Close(); err != nil {
		t.Fatal(err)
	}
	if s.Lease().Active("ledger.db") {
		t.Fatal("still active after close")
	}
}

func TestOwnershipTransferContenderProcess(t *testing.T) {
	if os.Getenv("DRYDOCK_TEST_TRANSFER_CHILD") != "1" {
		return
	}
	path := os.Getenv("DRYDOCK_TEST_TRANSFER_PATH")
	if path == "" {
		t.Fatal("missing transfer contender database path")
	}
	if _, err := fmt.Fprintln(os.Stdout, "READY"); err != nil {
		t.Fatal(err)
	}
	scanner := bufio.NewScanner(os.Stdin)
	for scanner.Scan() {
		switch scanner.Text() {
		case "probe":
			lease, err := AcquireControllerOwnership(path, "schedule-3-child")
			if errors.Is(err, ErrControllerOwned) {
				fmt.Fprintln(os.Stdout, "DENIED")
				continue
			}
			if err != nil {
				fmt.Fprintf(os.Stdout, "ERROR %v\n", err)
				continue
			}
			if err := lease.Release(); err != nil {
				fmt.Fprintf(os.Stdout, "ERROR release: %v\n", err)
				continue
			}
			fmt.Fprintln(os.Stdout, "ACQUIRED")
		case "close":
			return
		default:
			fmt.Fprintf(os.Stdout, "ERROR unknown command %q\n", scanner.Text())
		}
	}
	if err := scanner.Err(); err != nil {
		t.Fatal(err)
	}
}

func TestOwnershipIdentity(t *testing.T) {
	ctx := t.Context()
	exe := ownershipTestExecutable(t)
	dir := t.TempDir()
	shared, distinct := t.TempDir(), t.TempDir()
	db := filepath.Join(dir, "ledger.db")
	t.Setenv("TMPDIR", shared)
	// Close the seed store so even a hard link without WAL sidecars sees v2.
	seed, err := OpenOwned(ctx, db, "seed")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "q01", 1, nil), "admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if err := seed.Close(); err != nil {
		t.Fatal(err)
	}
	cwd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	relative, err := filepath.Rel(cwd, db)
	if err != nil {
		t.Fatal(err)
	}
	sym, hard := filepath.Join(dir, "sym"), filepath.Join(t.TempDir(), "hard")
	if err := os.Symlink(db, sym); err != nil {
		t.Fatal(err)
	}
	if err := os.Link(db, hard); err != nil {
		t.Fatal(err)
	}

	for _, end := range []string{"close", "kill"} {
		t.Run(end, func(t *testing.T) {
			t.Setenv("TMPDIR", shared)
			limit, cancel := context.WithTimeout(t.Context(), 30*time.Second)
			defer cancel()
			cmd := exec.CommandContext(limit, exe, "-test.run=^TestOwnershipHolderProcess$")
			cmd.Dir = dir
			cmd.Env = append(cmd.Environ(), "DRYDOCK_TEST_Q01_HOLDER="+dir)
			cmd.Stderr = os.Stderr
			in, err := cmd.StdinPipe()
			if err != nil {
				t.Fatal(err)
			}
			out, err := cmd.StdoutPipe()
			if err != nil {
				t.Fatal(err)
			}
			if err := cmd.Start(); err != nil {
				t.Fatal(err)
			}
			defer func() {
				if cmd.ProcessState == nil {
					cmd.Process.Kill()
					cmd.Wait()
				}
			}()
			ready, err := bufio.NewReader(out).ReadString('\n')
			if err != nil || ready != "ready\n" {
				t.Fatalf("holder startup %q: %v", ready, err)
			}
			before, err := os.ReadFile(db)
			if err != nil {
				t.Fatal(err)
			}
			for _, root := range []struct{ name, path string }{{"same", shared}, {"distinct", distinct}} {
				t.Setenv("TMPDIR", root.path)
				for _, alias := range []struct{ name, path string }{{"absolute", db}, {"relative", relative}, {"symlink", sym}, {"hardlink", hard}} {
					t.Run(root.name+"/"+alias.name, func(t *testing.T) {
						held, err := probeOwnershipHeld(alias.path)
						if err != nil || !held {
							t.Errorf("probe held=%t err=%v", held, err)
						}
						lease, err := AcquireControllerOwnership(alias.path, "competitor")
						if err == nil {
							lease.Release()
							t.Fatal("simultaneous lease")
						}
						if !errors.Is(err, ErrControllerOwned) {
							t.Fatalf("unexpected lease error: %v", err)
						}
						other, err := OpenOwned(ctx, alias.path, "competitor")
						if err == nil {
							other.Close()
							t.Fatal("simultaneous writable owner")
						}
						if !errors.Is(err, ErrControllerOwned) {
							t.Fatalf("unexpected store error: %v", err)
						}
					})
				}
			}
			observer, err := Open(ctx, db)
			if err != nil {
				t.Fatal(err)
			}
			if !observer.IsReadOnly() {
				t.Error("observer writable")
			}
			if err := observer.Close(); err != nil {
				t.Fatal(err)
			}
			after, err := os.ReadFile(db)
			if err != nil || !bytes.Equal(before, after) {
				t.Fatalf("main file changed or unreadable: %v", err)
			}
			if end == "kill" {
				if err := cmd.Process.Kill(); err != nil {
					t.Fatal(err)
				}
				err := cmd.Wait()
				var exit *exec.ExitError
				if !errors.As(err, &exit) || exit.Sys().(syscall.WaitStatus).Signal() != syscall.SIGKILL {
					t.Fatalf("unexpected termination: %v", err)
				}
			} else {
				if _, err := fmt.Fprintln(in, "close"); err != nil {
					t.Fatal(err)
				}
				if err := cmd.Wait(); err != nil {
					t.Fatal(err)
				}
			}
			// Reacquire from the other temporary root after a confirmed child exit.
			next, err := OpenOwned(ctx, db, "successor")
			if err != nil {
				t.Fatal(err)
			}
			defer next.Close()
			task, err := next.GetTask(ctx, "q01")
			if err != nil || task.State != TaskStateQueued || task.StateVersion != 1 {
				t.Fatalf("lost task: %+v %v", task, err)
			}
			if _, err := next.AdmitContract(ctx, makeParsedContract(t, "next-"+end, 1, nil), "admit-"+end, time.Now()); err != nil {
				t.Fatal(err)
			}
			// Other descriptors in the same process must neither inherit nor
			// release the lease when the observer or a failed contender closes.
			observer, err = Open(ctx, db)
			if err != nil {
				t.Fatal(err)
			}
			if !observer.IsReadOnly() {
				t.Error("same-process observer writable")
			}
			if err := observer.Close(); err != nil {
				t.Fatal(err)
			}
			for _, path := range []string{db, hard} {
				lease, err := AcquireControllerOwnership(path, "local")
				if err == nil {
					lease.Release()
					t.Fatal("duplicate local lease")
				}
				if !errors.Is(err, ErrControllerOwned) {
					t.Fatal(err)
				}
			}
			if err := next.CheckIntegrity(ctx); err != nil {
				t.Fatal(err)
			}
		})
	}
}

type ownershipSnapshot struct {
	Task                 TaskRecord
	Rows                 string
	Attempts             int
	Intents              int
	Completions          int
	Reservations         int
	Events               int
	Findings             int
	BudgetAccounts       int
	WorkerConsumed       int64
	VerificationConsumed int64
}

func snapshotOwnershipState(t *testing.T, s *Store, taskID string) ownershipSnapshot {
	t.Helper()
	ctx := t.Context()
	var result ownershipSnapshot
	var err error
	result.Task, err = s.GetTask(ctx, taskID)
	if err != nil {
		t.Fatal(err)
	}
	for _, query := range []struct {
		dst *int
		sql string
	}{
		{&result.Attempts, `SELECT COUNT(*) FROM attempts WHERE task_id = ?`},
		{&result.Intents, `SELECT COUNT(*) FROM operation_intents WHERE task_id = ?`},
		{&result.Completions, `SELECT COUNT(*) FROM operation_completions WHERE task_id = ?`},
		{&result.Reservations, `SELECT COUNT(*) FROM budget_reservations WHERE task_id = ?`},
		{&result.Events, `SELECT COUNT(*) FROM events WHERE task_id = ?`},
		{&result.Findings, `SELECT COUNT(*) FROM findings WHERE task_id = ?`},
	} {
		if err := s.db.QueryRowContext(ctx, query.sql, taskID).Scan(query.dst); err != nil {
			t.Fatal(err)
		}
	}
	if err := s.db.QueryRowContext(ctx, `
		SELECT COUNT(*), COALESCE(SUM(worker_consumed), 0), COALESCE(SUM(verification_consumed), 0)
		FROM budget_accounts WHERE task_id = ?`, taskID,
	).Scan(&result.BudgetAccounts, &result.WorkerConsumed, &result.VerificationConsumed); err != nil {
		t.Fatal(err)
	}
	result.Rows = snapshotAllProtectedRows(t, s)
	return result
}

func snapshotAllProtectedRows(t *testing.T, s *Store) string {
	t.Helper()
	rows, err := s.db.QueryContext(t.Context(), `SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name`)
	if err != nil {
		t.Fatal(err)
	}
	var tables []string
	for rows.Next() {
		var table string
		if err := rows.Scan(&table); err != nil {
			rows.Close()
			t.Fatal(err)
		}
		tables = append(tables, table)
	}
	if err := rows.Err(); err != nil {
		rows.Close()
		t.Fatal(err)
	}
	if err := rows.Close(); err != nil {
		t.Fatal(err)
	}
	var snapshot strings.Builder
	for _, table := range tables {
		query := `SELECT * FROM "` + strings.ReplaceAll(table, `"`, `""`) + `" ORDER BY rowid`
		rows, err := s.db.QueryContext(t.Context(), query)
		if err != nil {
			t.Fatal(err)
		}
		columns, err := rows.Columns()
		if err != nil {
			rows.Close()
			t.Fatal(err)
		}
		fmt.Fprintln(&snapshot, table, columns)
		for rows.Next() {
			values := make([]any, len(columns))
			pointers := make([]any, len(columns))
			for i := range values {
				pointers[i] = &values[i]
			}
			if err := rows.Scan(pointers...); err != nil {
				rows.Close()
				t.Fatal(err)
			}
			fmt.Fprintln(&snapshot, values)
		}
		if err := rows.Err(); err != nil {
			rows.Close()
			t.Fatal(err)
		}
		if err := rows.Close(); err != nil {
			t.Fatal(err)
		}
	}
	return snapshot.String()
}

func ownershipFileID(t *testing.T, path string) string {
	t.Helper()
	info, err := os.Stat(path)
	if err != nil {
		t.Fatal(err)
	}
	dev, ino, ok := fileDevIno(info)
	if !ok {
		t.Fatal("could not identify database inode")
	}
	return fmt.Sprintf("%d:%d", dev, ino)
}

func ownershipIntentRequest(taskID string) IntentRequest {
	return IntentRequest{
		TaskID: taskID, ContractRevision: 1, ExpectedState: TaskStateQueued, ExpectedStateVersion: 1,
		NextState: TaskStateRunning, OperationID: "op-ownership", OperationType: "worker_step",
		PayloadDigest: "sha256:ownership", PolicyRevision: "pol-1", ToolRef: "worker",
		StartAttempt: &StartAttemptSpec{AttemptID: "attempt-ownership", WorkerID: "fake-local-v1", LeaseID: "lease-ownership"},
		EventID:      "event-ownership", Actor: "controller", Now: time.Date(2026, 12, 19, 0, 0, 0, 0, time.UTC),
	}
}

func assertStorageIntegrity(t *testing.T, s *Store) {
	t.Helper()
	if err := s.CheckIntegrity(t.Context()); err != nil {
		t.Fatal(err)
	}
	rows, err := s.db.QueryContext(t.Context(), "PRAGMA foreign_key_check")
	if err != nil {
		t.Fatal(err)
	}
	defer rows.Close()
	if rows.Next() {
		t.Fatal("foreign_key_check returned a violation")
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
}

func TestOpenObserversDoNotCreateOrMutate(t *testing.T) {
	ctx := t.Context()
	for _, open := range []struct {
		name string
		fn   func(context.Context, string) (*Store, error)
	}{{"Open", Open}, {"OpenReadOnly", OpenReadOnly}} {
		t.Run("missing/"+open.name, func(t *testing.T) {
			path := filepath.Join(t.TempDir(), "missing.db")
			if s, err := open.fn(ctx, path); err == nil {
				_ = s.Close()
				t.Fatal("observer opened a missing database")
			}
			if _, err := os.Stat(path); !errors.Is(err, os.ErrNotExist) {
				t.Fatalf("observer changed missing path: %v", err)
			}
			for _, suffix := range []string{"-wal", "-shm", ".owner.lock"} {
				if _, err := os.Stat(path + suffix); !errors.Is(err, os.ErrNotExist) {
					t.Fatalf("observer created missing sidecar %q: %v", suffix, err)
				}
			}
		})
	}

	path := filepath.Join(t.TempDir(), "owned.db")
	owner, err := OpenOwned(ctx, path, "initializer")
	if err != nil {
		t.Fatal(err)
	}
	if owner.IsReadOnly() || owner.Lease() == nil || !owner.Lease().Active(path) || owner.Info().SchemaVersion != CurrentSchemaVersion {
		t.Fatal("explicit owner did not initialize a writable current-schema ledger")
	}
	if _, err := owner.AdmitContract(ctx, makeParsedContract(t, "task-observer", 1, nil), "event-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if err := owner.Close(); err != nil {
		t.Fatal(err)
	}

	for _, open := range []struct {
		name string
		fn   func(context.Context, string) (*Store, error)
	}{{"Open", Open}, {"OpenReadOnly", OpenReadOnly}} {
		t.Run("existing/"+open.name, func(t *testing.T) {
			observer, err := open.fn(ctx, path)
			if err != nil {
				t.Fatal(err)
			}
			defer observer.Close()
			if !observer.IsReadOnly() || observer.Lease() != nil || !observer.Info().ReadOnly {
				t.Fatal("unleased observer is not read-only")
			}
			before := snapshotOwnershipState(t, observer, "task-observer")
			if _, err := observer.CommitIntent(ctx, ownershipIntentRequest("task-observer")); !errors.Is(err, ErrOwnershipRequired) {
				t.Fatalf("expected ErrOwnershipRequired, got %v", err)
			}
			callbackRan := false
			if err := observer.withImmediateTx(ctx, func(*sql.Conn) error {
				callbackRan = true
				return nil
			}); !errors.Is(err, ErrOwnershipRequired) || callbackRan {
				t.Fatalf("central transaction guard did not reject observer: callback=%t err=%v", callbackRan, err)
			}
			if after := snapshotOwnershipState(t, observer, "task-observer"); after != before {
				t.Fatalf("observer mutation changed protected state: before=%+v after=%+v", before, after)
			}
			assertStorageIntegrity(t, observer)
		})
	}
}

func TestIndependentObserverMutationHelper(t *testing.T) {
	if os.Getenv("DRYDOCK_TEST_OBSERVER_CHILD") != "1" {
		return
	}
	ctx, cancel := context.WithTimeout(t.Context(), 10*time.Second)
	defer cancel()
	path := os.Getenv("DRYDOCK_TEST_OBSERVER_PATH")
	taskID := os.Getenv("DRYDOCK_TEST_OBSERVER_TASK")
	observer, err := Open(ctx, path)
	if err != nil {
		t.Fatal(err)
	}
	defer observer.Close()
	if !observer.IsReadOnly() || observer.Lease() != nil {
		t.Fatal("child did not open as an unleased observer")
	}
	task, err := observer.GetTask(ctx, taskID)
	if err != nil || task.State != TaskStateQueued || task.StateVersion != 1 {
		t.Fatalf("unexpected pre-open task: %+v %v", task, err)
	}
	if _, err := fmt.Fprintf(os.Stdout, "READY %s %d %s %s\n", task.State, task.StateVersion, ownershipFileID(t, path), observer.ownerSessionID()); err != nil {
		t.Fatal(err)
	}
	scanner := bufio.NewScanner(os.Stdin)
	if !scanner.Scan() || scanner.Text() != "write" {
		return
	}
	held, err := probeOwnershipHeld(path)
	if err != nil || !held {
		fmt.Fprintln(os.Stdout, "RESULT WRONG_OWNER")
		return
	}
	if _, err := observer.CommitIntent(ctx, ownershipIntentRequest(taskID)); errors.Is(err, ErrOwnershipRequired) {
		fmt.Fprintf(os.Stdout, "RESULT DENIED held=%t session=%s\n", held, observer.ownerSessionID())
	} else {
		fmt.Fprintf(os.Stdout, "RESULT UNEXPECTED %v\n", err)
	}
	if !scanner.Scan() || scanner.Text() != "close" {
		return
	}
}

func TestPreopenedObserversCannotMutateDuringOwnership(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 20*time.Second)
	defer cancel()
	exe := ownershipTestExecutable(t)
	path := filepath.Join(t.TempDir(), "ledger.db")
	seed, err := OpenOwned(ctx, path, "seed")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "task-owned", 1, nil), "event-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if err := seed.Close(); err != nil {
		t.Fatal(err)
	}

	observer, err := Open(ctx, path)
	if err != nil {
		t.Fatal(err)
	}
	defer observer.Close()
	if !observer.IsReadOnly() || observer.Lease() != nil {
		t.Fatal("pre-opened observer is not read-only")
	}

	cmd := exec.CommandContext(ctx, exe, "-test.run=^TestIndependentObserverMutationHelper$")
	cmd.Env = append(cmd.Environ(), "DRYDOCK_TEST_OBSERVER_CHILD=1", "DRYDOCK_TEST_OBSERVER_PATH="+path, "DRYDOCK_TEST_OBSERVER_TASK=task-owned")
	cmd.Stderr = os.Stderr
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	waited := false
	t.Cleanup(func() {
		if !waited {
			_, _ = fmt.Fprintln(stdin, "close")
			_ = stdin.Close()
			_ = cmd.Wait()
		}
	})
	reader := bufio.NewReader(stdout)
	ready, err := reader.ReadString('\n')
	readyFields := strings.Fields(ready)
	targetID := ownershipFileID(t, path)
	if err != nil || len(readyFields) != 5 || strings.Join(readyFields[:3], " ") != "READY QUEUED 1" || readyFields[3] != targetID {
		t.Fatalf("observer child did not reach pre-open barrier: %q %v", ready, err)
	}

	owner, err := OpenOwned(ctx, path, "controller-owner")
	if err != nil {
		t.Fatal(err)
	}
	defer owner.Close()
	control, err := OpenOwned(ctx, filepath.Join(t.TempDir(), "control.db"), "matched-control")
	if err != nil {
		t.Fatal(err)
	}
	defer control.Close()
	if _, err := control.AdmitContract(ctx, makeParsedContract(t, "task-control", 1, nil), "control-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if _, err := control.CommitIntent(ctx, ownershipIntentRequest("task-control")); err != nil {
		t.Fatalf("matched authorized control failed: %v", err)
	}
	controlID := ownershipFileID(t, control.DBPath())
	if controlID == targetID {
		t.Fatal("matched control is not on a separate inode")
	}
	if !owner.Lease().Active(path) {
		t.Fatal("legitimate owner lost its lease before observer checks")
	}
	before := snapshotOwnershipState(t, owner, "task-owned")
	if before.Task.State != TaskStateQueued || before.Task.StateVersion != 1 || before.Attempts != 0 || before.Intents != 0 || before.Reservations != 0 {
		t.Fatalf("target was not otherwise eligible: %+v", before)
	}
	request := ownershipIntentRequest("task-owned")
	if _, err := observer.CommitIntent(ctx, request); !errors.Is(err, ErrOwnershipRequired) {
		t.Fatalf("pre-opened same-process observer returned %v", err)
	}
	if after := snapshotOwnershipState(t, owner, "task-owned"); after != before {
		t.Fatalf("same-process observer changed protected state: before=%+v after=%+v", before, after)
	}
	if _, err := fmt.Fprintln(stdin, "write"); err != nil {
		t.Fatal(err)
	}
	result, err := reader.ReadString('\n')
	if err != nil || result != fmt.Sprintf("RESULT DENIED held=true session=%s\n", readyFields[4]) {
		t.Fatalf("separate-process observer result %q: %v", result, err)
	}
	if readyFields[4] == owner.Lease().SessionID() {
		t.Fatal("observer session unexpectedly matched controller owner")
	}
	t.Logf("schedule 1 target inode=%s observer session=%s owner session=%s control inode=%s before=%+v observer result=%q", targetID, readyFields[4], owner.Lease().SessionID(), controlID, before, result)
	if after := snapshotOwnershipState(t, owner, "task-owned"); after != before || !owner.Lease().Active(path) {
		t.Fatalf("observer changed state or displaced owner: before=%+v after=%+v", before, after)
	}
	if _, err := owner.CommitIntent(ctx, request); err != nil {
		t.Fatalf("legitimate owner could not mutate eligible target after denials: %v", err)
	}
	if task, err := owner.GetTask(ctx, "task-owned"); err != nil || task.State != TaskStateRunning || task.StateVersion != 2 {
		t.Fatalf("owner did not remain operational: %+v %v", task, err)
	}
	afterOwner := snapshotOwnershipState(t, owner, "task-owned")
	t.Logf("schedule 1 owner result state=%s version=%d snapshot=%+v", afterOwner.Task.State, afterOwner.Task.StateVersion, afterOwner)
	if _, err := fmt.Fprintln(stdin, "close"); err != nil {
		t.Fatal(err)
	}
	if err := cmd.Wait(); err != nil {
		waited = true
		t.Fatal(err)
	}
	waited = true
	assertStorageIntegrity(t, owner)
}

func TestObserverOpenOverlapProcessHelper(t *testing.T) {
	if os.Getenv("DRYDOCK_TEST_OPEN_OVERLAP_CHILD") != "1" {
		return
	}
	ctx, cancel := context.WithTimeout(t.Context(), 15*time.Second)
	defer cancel()
	path := os.Getenv("DRYDOCK_TEST_OPEN_OVERLAP_PATH")
	taskID := os.Getenv("DRYDOCK_TEST_OPEN_OVERLAP_TASK")
	scanner := bufio.NewScanner(os.Stdin)
	continued := false
	observer, err := openObserver(ctx, path, func() {
		fmt.Fprintln(os.Stdout, "PRECONNECT")
		continued = scanner.Scan() && scanner.Text() == "continue"
	})
	if err != nil {
		t.Fatal(err)
	}
	defer observer.Close()
	if !continued {
		return
	}
	if !observer.IsReadOnly() || observer.Lease() != nil {
		t.Fatal("overlapping process did not open as an observer")
	}
	task, err := observer.GetTask(ctx, taskID)
	if err != nil || task.State != TaskStateQueued || task.StateVersion != 1 {
		t.Fatalf("unexpected target after owner acquisition: %+v %v", task, err)
	}
	fmt.Fprintf(os.Stdout, "READY %s %d %s %s\n", task.State, task.StateVersion, ownershipFileID(t, path), observer.ownerSessionID())
	if !scanner.Scan() || scanner.Text() != "write" {
		return
	}
	held, err := probeOwnershipHeld(path)
	if err != nil || !held {
		fmt.Fprintln(os.Stdout, "RESULT WRONG_OWNER")
		return
	}
	if _, err := observer.CommitIntent(ctx, ownershipIntentRequest(taskID)); errors.Is(err, ErrOwnershipRequired) {
		fmt.Fprintf(os.Stdout, "RESULT DENIED held=%t session=%s\n", held, observer.ownerSessionID())
	} else {
		fmt.Fprintf(os.Stdout, "RESULT UNEXPECTED %v\n", err)
	}
	if !scanner.Scan() || scanner.Text() != "close" {
		return
	}
}

func TestOwnershipAcquiredDuringObserverOpenInOtherProcess(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 20*time.Second)
	defer cancel()
	path := filepath.Join(t.TempDir(), "ledger.db")
	seed, err := OpenOwned(ctx, path, "seed")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "task-open-process", 1, nil), "event-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if err := seed.Close(); err != nil {
		t.Fatal(err)
	}
	exe := ownershipTestExecutable(t)
	cmd := exec.CommandContext(ctx, exe, "-test.run=^TestObserverOpenOverlapProcessHelper$", "-test.timeout=15s")
	cmd.Env = append(cmd.Environ(), "DRYDOCK_TEST_OPEN_OVERLAP_CHILD=1", "DRYDOCK_TEST_OPEN_OVERLAP_PATH="+path, "DRYDOCK_TEST_OPEN_OVERLAP_TASK=task-open-process")
	cmd.Stderr = os.Stderr
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	waited := false
	t.Cleanup(func() {
		if !waited {
			_ = stdin.Close()
			_ = cmd.Wait()
		}
	})
	reader := bufio.NewReader(stdout)
	preconnect, err := reader.ReadString('\n')
	if err != nil || preconnect != "PRECONNECT\n" {
		t.Fatalf("child did not pause after preflight: %q %v", preconnect, err)
	}
	owner, err := OpenOwned(ctx, path, "overlap-owner")
	if err != nil {
		t.Fatal(err)
	}
	defer owner.Close()
	if _, err := owner.AdmitContract(ctx, makeParsedContract(t, "task-open-control", 1, nil), "event-control", time.Now()); err != nil {
		t.Fatal(err)
	}
	before := snapshotOwnershipState(t, owner, "task-open-process")
	if before.Task.State != TaskStateQueued || before.Task.StateVersion != 1 || before.Attempts != 0 || before.Intents != 0 || before.Reservations != 0 {
		t.Fatalf("overlap target was not eligible: %+v", before)
	}
	if _, err := fmt.Fprintln(stdin, "continue"); err != nil {
		t.Fatal(err)
	}
	ready, err := reader.ReadString('\n')
	fields := strings.Fields(ready)
	if err != nil || len(fields) != 5 || strings.Join(fields[:3], " ") != "READY QUEUED 1" || fields[3] != ownershipFileID(t, path) {
		t.Fatalf("overlap observer did not report current ledger: %q %v", ready, err)
	}
	if fields[4] == owner.Lease().SessionID() {
		t.Fatal("observer session unexpectedly matched owner")
	}
	t.Logf("schedule 2 process barrier preconnect before acquisition; inode=%s observer session=%s owner session=%s before=%+v", fields[3], fields[4], owner.Lease().SessionID(), before)
	if _, err := fmt.Fprintln(stdin, "write"); err != nil {
		t.Fatal(err)
	}
	result, err := reader.ReadString('\n')
	if err != nil || result != fmt.Sprintf("RESULT DENIED held=true session=%s\n", fields[4]) {
		t.Fatalf("overlap observer result %q: %v", result, err)
	}
	if after := snapshotOwnershipState(t, owner, "task-open-process"); after != before || !owner.Lease().Active(path) {
		t.Fatalf("overlap observer changed state or displaced owner: before=%+v after=%+v", before, after)
	}
	if _, err := owner.GetTask(ctx, "task-open-control"); err != nil {
		t.Fatalf("authorized owner operation did not persist during Open overlap: %v", err)
	}
	if _, err := fmt.Fprintln(stdin, "close"); err != nil {
		t.Fatal(err)
	}
	err = cmd.Wait()
	waited = true
	if err != nil {
		t.Fatal(err)
	}
	assertStorageIntegrity(t, owner)
}

func TestOwnershipAcquiredDuringObserverOpen(t *testing.T) {
	ctx, cancel := context.WithTimeout(t.Context(), 15*time.Second)
	defer cancel()
	path := filepath.Join(t.TempDir(), "ledger.db")
	seed, err := OpenOwned(ctx, path, "seed")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "task-open-overlap", 1, nil), "event-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	if err := seed.Close(); err != nil {
		t.Fatal(err)
	}

	entered, resume := make(chan struct{}), make(chan struct{})
	opened := make(chan struct {
		store *Store
		err   error
	}, 1)
	go func() {
		store, err := openObserver(ctx, path, func() {
			close(entered)
			<-resume
		})
		opened <- struct {
			store *Store
			err   error
		}{store: store, err: err}
	}()
	var resumeOnce sync.Once
	resumeOpen := func() { resumeOnce.Do(func() { close(resume) }) }
	openResultReceived := false
	defer func() {
		resumeOpen()
		if !openResultReceived {
			select {
			case result := <-opened:
				if result.store != nil {
					_ = result.store.Close()
				}
			case <-ctx.Done():
				t.Errorf("observer open goroutine did not clean up")
			}
		}
	}()
	select {
	case <-entered:
	case <-ctx.Done():
		t.Fatal("observer did not reach synchronized open barrier")
	}

	owner, err := OpenOwned(ctx, path, "overlap-owner")
	if err != nil {
		t.Fatal(err)
	}
	defer owner.Close()
	if _, err := owner.CommitIntent(ctx, ownershipIntentRequest("task-open-overlap")); err != nil {
		t.Fatal(err)
	}
	resumeOpen()
	var result struct {
		store *Store
		err   error
	}
	select {
	case result = <-opened:
		openResultReceived = true
	case <-ctx.Done():
		t.Fatal("observer open did not finish after ownership acquisition")
	}
	if result.err != nil {
		t.Fatal(result.err)
	}
	defer result.store.Close()
	if !result.store.IsReadOnly() || result.store.Lease() != nil {
		t.Fatal("observer overlapping ownership acquisition became writable")
	}
	t.Logf("schedule 2 barrier entered before owner acquisition; inode=%s owner session=%s observer session=%s", ownershipFileID(t, path), owner.Lease().SessionID(), result.store.ownerSessionID())
	task, err := result.store.GetTask(ctx, "task-open-overlap")
	if err != nil || task.State != TaskStateRunning || task.StateVersion != 2 {
		t.Fatalf("observer did not read owner state: %+v %v", task, err)
	}
	before := snapshotOwnershipState(t, owner, "task-open-overlap")
	if _, err := result.store.AdmitContract(ctx, makeParsedContract(t, "task-open-denied", 1, nil), "denied", time.Now()); !errors.Is(err, ErrOwnershipRequired) {
		t.Fatalf("overlapping observer mutation returned %v", err)
	}
	if after := snapshotOwnershipState(t, owner, "task-open-overlap"); after != before {
		t.Fatalf("overlapping observer changed protected state: before=%+v after=%+v", before, after)
	}
	assertStorageIntegrity(t, owner)
}

func TestOwnershipLeaseSpansTransactionResolution(t *testing.T) {
	for _, method := range []string{"release", "close"} {
		for _, outcome := range []string{"commit", "rollback"} {
			t.Run(method+"/"+outcome, func(t *testing.T) {
				runOwnershipTransferCase(t, method, outcome == "commit")
			})
		}
	}
}

func startOwnershipTransferContender(t *testing.T, ctx context.Context, path string) (func() string, func()) {
	t.Helper()
	exe := ownershipTestExecutable(t)
	cmd := exec.CommandContext(ctx, exe, "-test.run=^TestOwnershipTransferContenderProcess$")
	cmd.Env = append(cmd.Environ(), "DRYDOCK_TEST_TRANSFER_CHILD=1", "DRYDOCK_TEST_TRANSFER_PATH="+path)
	cmd.Stderr = os.Stderr
	stdin, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	stop := func() {
		if _, err := fmt.Fprintln(stdin, "close"); err != nil {
			t.Errorf("send transfer contender close: %v", err)
		}
		_ = stdin.Close()
		if err := cmd.Wait(); err != nil {
			t.Errorf("transfer contender did not exit cleanly: %v", err)
		} else {
			t.Log("schedule 3 child contender exited cleanly")
		}
	}
	reader := bufio.NewReader(stdout)
	ready, err := reader.ReadString('\n')
	if err != nil || strings.TrimSpace(ready) != "READY" {
		stop()
		t.Fatalf("transfer contender did not become ready: %q %v", ready, err)
	}
	return func() string {
		t.Helper()
		if _, err := fmt.Fprintln(stdin, "probe"); err != nil {
			t.Fatalf("send transfer contender probe: %v", err)
		}
		result, err := reader.ReadString('\n')
		if err != nil {
			t.Fatalf("read transfer contender result: %v", err)
		}
		return strings.TrimSpace(result)
	}, stop
}

func waitForQueuedLeaseWriter(t *testing.T, ctx context.Context, lease *OwnershipLease) {
	t.Helper()
	for {
		if !lease.mu.TryRLock() {
			return
		}
		lease.mu.RUnlock()
		select {
		case <-ctx.Done():
			t.Fatalf("ownership release did not queue behind the active mutation: %v", ctx.Err())
		case <-time.After(time.Millisecond):
		}
	}
}

func waitForStoreClosed(t *testing.T, ctx context.Context, db *sql.DB) {
	t.Helper()
	for {
		conn, err := db.Conn(ctx)
		// Go 1.24.5 keeps database/sql's errDBClosed private. Match only its
		// exact pool error with a live context. Other errors must fail the test.
		if err != nil && ctx.Err() == nil && err.Error() == "sql: database is closed" {
			return
		}
		if err != nil {
			t.Fatalf("observe database pool close: %v", err)
		}
		if err := conn.Close(); err != nil {
			t.Fatalf("close observation connection: %v", err)
		}
		select {
		case <-ctx.Done():
			t.Fatalf("Store.Close did not close the database pool: %v", ctx.Err())
		case <-time.After(time.Millisecond):
		}
	}
}

func runOwnershipTransferCase(t *testing.T, method string, commit bool) {
	t.Helper()
	ctx, cancel := context.WithTimeout(t.Context(), 15*time.Second)
	defer cancel()
	s, path := openTempStore(t)
	if _, err := s.AdmitContract(ctx, makeParsedContract(t, "task-transfer", 1, nil), "event-admit", time.Now()); err != nil {
		t.Fatal(err)
	}
	request := ownershipIntentRequest("task-transfer")
	oldSession := s.Lease().SessionID()
	t.Logf("schedule 3 begin method=%s commit=%t inode=%s owner session=%s task=QUEUED v1", method, commit, ownershipFileID(t, path), oldSession)
	injected := errors.New("injected transaction rollback")
	atBoundary, resume := make(chan struct{}), make(chan bool, 1)
	var resumeOnce sync.Once
	resumeTransaction := func(shouldCommit bool) {
		resumeOnce.Do(func() { resume <- shouldCommit })
	}
	s.SetFaultHook(func(point string) error {
		if point != "before_commit" {
			return nil
		}
		close(atBoundary)
		if !<-resume {
			return injected
		}
		return nil
	})
	txDone := make(chan error, 1)
	transferDone := make(chan error, 1)
	transferHasStarted := false
	txReceived := false
	transferReceived := false
	t.Cleanup(func() {
		resumeOnce.Do(func() { resume <- false })
		if !txReceived {
			select {
			case <-txDone:
			case <-time.After(5 * time.Second):
				t.Errorf("pending transaction did not clean up")
			}
		}
		if transferHasStarted && !transferReceived {
			select {
			case <-transferDone:
			case <-time.After(5 * time.Second):
				t.Errorf("pending ownership transfer did not clean up")
			}
		}
	})
	go func() {
		_, err := s.CommitIntent(ctx, request)
		txDone <- err
	}()
	select {
	case <-atBoundary:
	case <-ctx.Done():
		t.Fatal("transaction did not reach the pre-commit barrier")
	}

	contenderProbe, stopContender := startOwnershipTransferContender(t, ctx, path)
	// Reap the child before defer cancel runs. t.Cleanup runs after the
	// test context is canceled, which can kill a healthy contender.
	defer stopContender()
	if result := contenderProbe(); result != "DENIED" {
		t.Fatalf("separate-process contender during pending transaction: %s", result)
	}

	transferStartedCh := make(chan struct{})
	transferHasStarted = true
	go func() {
		close(transferStartedCh)
		if method == "close" {
			transferDone <- s.Close()
			return
		}
		transferDone <- s.Lease().Release()
	}()
	<-transferStartedCh
	if method == "close" {
		waitForStoreClosed(t, ctx, s.db)
	} else {
		waitForQueuedLeaseWriter(t, ctx, s.Lease())
	}
	t.Logf("schedule 3 transfer barrier method=%s observed=%s", method, map[string]string{"close": "database pool closed", "release": "release writer queued behind mutation guard"}[method])
	select {
	case err := <-transferDone:
		transferReceived = true
		t.Fatalf("%s returned before transaction resolution: %v", method, err)
	default:
	}
	if result := contenderProbe(); result != "DENIED" {
		t.Fatalf("separate-process contender during pending %s: %s", method, result)
	}

	resumeTransaction(commit)
	var txErr error
	select {
	case txErr = <-txDone:
		txReceived = true
	case <-ctx.Done():
		t.Fatal("transaction did not resolve after release barrier")
	}
	if commit && txErr != nil {
		t.Fatalf("expected transaction commit, got %v", txErr)
	}
	if !commit && !errors.Is(txErr, injected) {
		t.Fatalf("expected injected rollback, got %v", txErr)
	}
	select {
	case err := <-transferDone:
		transferReceived = true
		if err != nil {
			t.Fatalf("%s failed after transaction resolution: %v", method, err)
		}
	case <-ctx.Done():
		t.Fatalf("%s did not finish after transaction resolution", method)
	}
	if result := contenderProbe(); result != "ACQUIRED" {
		t.Fatalf("separate-process successor after %s: %s", method, result)
	}

	next, err := OpenOwned(ctx, path, "successor")
	if err != nil {
		t.Fatalf("successor could not acquire after %s: %v", method, err)
	}
	defer next.Close()

	beforeStale := snapshotOwnershipState(t, next, "task-transfer")
	_, oldWriteErr := s.CommitIntent(ctx, request)
	if !errors.Is(oldWriteErr, ErrOwnershipRequired) {
		t.Fatalf("stale handle mutation was not authority-fenced: %v", oldWriteErr)
	}
	afterStale := snapshotOwnershipState(t, next, "task-transfer")
	if afterStale != beforeStale {
		t.Fatalf("stale handle changed successor state: before=%+v after=%+v", beforeStale, afterStale)
	}
	t.Logf("schedule 3 handoff method=%s commit=%t old session=%s successor session=%s stale_result=%v before_stale=%+v after_stale=%+v", method, commit, oldSession, next.Lease().SessionID(), oldWriteErr, beforeStale, afterStale)
	after := afterStale
	if commit {
		if after.Task.State != TaskStateRunning || after.Task.StateVersion != 2 || after.Intents != 1 || after.Attempts != 1 || after.Completions != 0 {
			t.Fatalf("commit did not persist atomically: %+v", after)
		}
	} else if after.Task.State != TaskStateQueued || after.Task.StateVersion != 1 || after.Intents != 0 || after.Attempts != 0 || after.Completions != 0 || after.Reservations != 0 {
		t.Fatalf("rollback left protected state behind: %+v", after)
	}
	if _, err := next.AdmitContract(ctx, makeParsedContract(t, "task-successor", 1, nil), "event-successor", time.Now()); err != nil {
		t.Fatalf("successor could not perform a legitimate mutation: %v", err)
	}
	assertStorageIntegrity(t, next)
}

type fileIntegritySnapshot struct {
	dev   uint64
	ino   uint64
	nlink uint64
	size  int
	hash  string
	raw   []byte
}

func captureFileIntegrity(t *testing.T, path string) fileIntegritySnapshot {
	t.Helper()
	fi, err := os.Lstat(path)
	if err != nil {
		t.Fatalf("lstat %s: %v", path, err)
	}
	dev, ino, ok := fileDevIno(fi)
	nlink, nlinkOK := fileNlink(fi)
	if !ok || !nlinkOK {
		t.Fatalf("stat identity unavailable for %s", path)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read %s: %v", path, err)
	}
	sum := sha256.Sum256(raw)
	return fileIntegritySnapshot{
		dev:   dev,
		ino:   ino,
		nlink: nlink,
		size:  len(raw),
		hash:  hex.EncodeToString(sum[:]),
		raw:   raw,
	}
}

func assertFileIntegrityEqual(t *testing.T, label string, before, after fileIntegritySnapshot) {
	t.Helper()
	if before.dev != after.dev || before.ino != after.ino || before.nlink != after.nlink ||
		before.size != after.size || before.hash != after.hash || !bytes.Equal(before.raw, after.raw) {
		t.Fatalf("%s modified: before=(dev=%d ino=%d nlink=%d size=%d sha256=%s) after=(dev=%d ino=%d nlink=%d size=%d sha256=%s)",
			label, before.dev, before.ino, before.nlink, before.size, before.hash,
			after.dev, after.ino, after.nlink, after.size, after.hash)
	}
}

var allSchemaV2Tables = []string{
	"schema_migrations",
	"contract_revisions",
	"tasks",
	"attempts",
	"operation_intents",
	"operation_completions",
	"budget_accounts",
	"budget_reservations",
	"events",
	"findings",
	"artifact_refs",
}

func snapshotAllTables(t *testing.T, s *Store) string {
	t.Helper()
	ctx := t.Context()
	var buf strings.Builder
	for _, tbl := range allSchemaV2Tables {
		rows, err := s.db.QueryContext(ctx, "SELECT * FROM "+tbl+" ORDER BY rowid")
		if err != nil {
			t.Fatalf("query %s: %v", tbl, err)
		}
		cols, err := rows.Columns()
		if err != nil {
			_ = rows.Close()
			t.Fatalf("columns %s: %v", tbl, err)
		}
		fmt.Fprintf(&buf, "[%s:%s]\n", tbl, strings.Join(cols, ","))
		vals := make([]any, len(cols))
		ptrs := make([]any, len(cols))
		for i := range vals {
			ptrs[i] = &vals[i]
		}
		for rows.Next() {
			if err := rows.Scan(ptrs...); err != nil {
				_ = rows.Close()
				t.Fatalf("scan %s: %v", tbl, err)
			}
			for i, v := range vals {
				if i > 0 {
					buf.WriteByte('|')
				}
				switch b := v.(type) {
				case []byte:
					buf.WriteString(string(b))
				default:
					fmt.Fprintf(&buf, "%v", v)
				}
			}
			buf.WriteByte('\n')
		}
		if err := rows.Err(); err != nil {
			_ = rows.Close()
			t.Fatalf("rows %s: %v", tbl, err)
		}
		_ = rows.Close()
	}
	return buf.String()
}

func TestDiagnosticSidecarIntegrity(t *testing.T) {
	ctx := t.Context()

	t.Run("hardlink_sentinel", func(t *testing.T) {
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		sentinelPath := filepath.Join(dir, "sentinel.txt")
		sidecarPath := dbPath + ".owner.lock"

		seed, err := OpenOwned(ctx, dbPath, "seed")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "task-sentinel", 1, nil), "admit-sentinel", time.Now()); err != nil {
			t.Fatal(err)
		}
		if err := seed.Close(); err != nil {
			t.Fatal(err)
		}
		if err := os.Remove(sidecarPath); err != nil && !errors.Is(err, os.ErrNotExist) {
			t.Fatal(err)
		}
		if err := os.WriteFile(sentinelPath, []byte("sentinel-protected-content-v1\n"), 0o600); err != nil {
			t.Fatal(err)
		}
		if err := os.Link(sentinelPath, sidecarPath); err != nil {
			t.Fatal(err)
		}

		before := captureFileIntegrity(t, sentinelPath)
		if before.nlink != 2 {
			t.Fatalf("expected sentinel nlink=2, got %d", before.nlink)
		}

		if s, err := OpenOwned(ctx, dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if s != nil {
				_ = s.Close()
			}
			t.Fatalf("OpenOwned expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		if l, err := AcquireControllerOwnership(dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if l != nil {
				_ = l.Release()
			}
			t.Fatalf("AcquireControllerOwnership expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		// Exercise post-open descriptor verification directly as defense-in-depth.
		dbFI, err := os.Stat(dbPath)
		if err != nil {
			t.Fatal(err)
		}
		dbDev, dbIno, ok := fileDevIno(dbFI)
		if !ok {
			t.Fatal("missing db identity")
		}
		if err := writeDiagnosticSidecar(sidecarPath, dbDev, dbIno, "attacker", "sid-direct"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			t.Fatalf("writeDiagnosticSidecar expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}

		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected no leaked OFD lock after rejection: held=%t err=%v", held, err)
		}
		after := captureFileIntegrity(t, sentinelPath)
		assertFileIntegrityEqual(t, "hard-linked sentinel", before, after)

		// Removing only the unsafe sidecar link allows normal acquisition while sentinel remains intact.
		if err := os.Remove(sidecarPath); err != nil {
			t.Fatal(err)
		}
		owner, err := OpenOwned(ctx, dbPath, "legitimate")
		if err != nil {
			t.Fatalf("expected OpenOwned to succeed after removing unsafe sidecar: %v", err)
		}
		defer owner.Close()
		assertStorageIntegrity(t, owner)
		afterCleanup := captureFileIntegrity(t, sentinelPath)
		if afterCleanup.size != before.size || afterCleanup.hash != before.hash || !bytes.Equal(afterCleanup.raw, before.raw) {
			t.Fatalf("sentinel bytes changed after recovery: before=%s after=%s", before.hash, afterCleanup.hash)
		}
	})

	t.Run("hardlink_ledger", func(t *testing.T) {
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		sidecarPath := dbPath + ".owner.lock"

		seed, err := OpenOwned(ctx, dbPath, "seed")
		if err != nil {
			t.Fatal(err)
		}
		if _, err := seed.AdmitContract(ctx, makeParsedContract(t, "task-ledger", 1, nil), "admit-ledger", time.Now()); err != nil {
			t.Fatal(err)
		}
		beforeRows := snapshotAllTables(t, seed)
		assertStorageIntegrity(t, seed)
		if err := seed.Close(); err != nil {
			t.Fatal(err)
		}
		if err := os.Remove(sidecarPath); err != nil && !errors.Is(err, os.ErrNotExist) {
			t.Fatal(err)
		}
		if err := os.Link(dbPath, sidecarPath); err != nil {
			t.Fatal(err)
		}

		before := captureFileIntegrity(t, dbPath)
		if before.nlink != 2 {
			t.Fatalf("expected ledger nlink=2, got %d", before.nlink)
		}

		if s, err := OpenOwned(ctx, dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if s != nil {
				_ = s.Close()
			}
			t.Fatalf("OpenOwned expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		if l, err := AcquireControllerOwnership(dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if l != nil {
				_ = l.Release()
			}
			t.Fatalf("AcquireControllerOwnership expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		if err := writeDiagnosticSidecar(sidecarPath, before.dev, before.ino, "attacker", "sid-direct"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			t.Fatalf("writeDiagnosticSidecar expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}

		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected no leaked OFD lock after rejection: held=%t err=%v", held, err)
		}
		after := captureFileIntegrity(t, dbPath)
		assertFileIntegrityEqual(t, "hard-linked ledger", before, after)

		// Unlinking only the sidecar alias preserves full logical and SQLite integrity.
		if err := os.Remove(sidecarPath); err != nil {
			t.Fatal(err)
		}
		reopened, err := OpenOwned(ctx, dbPath, "successor")
		if err != nil {
			t.Fatalf("expected OpenOwned to succeed after removing sidecar link: %v", err)
		}
		defer reopened.Close()
		assertStorageIntegrity(t, reopened)
		afterRows := snapshotAllTables(t, reopened)
		if afterRows != beforeRows {
			t.Fatalf("11-table logical state changed after hardlink_ledger rejection")
		}
	})

	t.Run("symlink", func(t *testing.T) {
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		targetPath := filepath.Join(dir, "target.txt")
		sidecarPath := dbPath + ".owner.lock"

		if err := os.WriteFile(targetPath, []byte("symlink-target-content\n"), 0o600); err != nil {
			t.Fatal(err)
		}
		if err := os.Symlink(targetPath, sidecarPath); err != nil {
			t.Fatal(err)
		}
		before := captureFileIntegrity(t, targetPath)

		if s, err := OpenOwned(ctx, dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if s != nil {
				_ = s.Close()
			}
			t.Fatalf("OpenOwned expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		if l, err := AcquireControllerOwnership(dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if l != nil {
				_ = l.Release()
			}
			t.Fatalf("AcquireControllerOwnership expected ErrUnsafeDiagnosticSidecar, got %v", err)
		}
		if err := writeDiagnosticSidecar(sidecarPath, 0, 0, "attacker", "sid-direct"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) || !errors.Is(err, syscall.ELOOP) {
			t.Fatalf("writeDiagnosticSidecar expected ErrUnsafeDiagnosticSidecar+ELOOP, got %v", err)
		}

		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected no leaked OFD lock: held=%t err=%v", held, err)
		}
		after := captureFileIntegrity(t, targetPath)
		assertFileIntegrityEqual(t, "symlink target", before, after)
	})

	t.Run("non_regular_directory", func(t *testing.T) {
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		sidecarPath := dbPath + ".owner.lock"

		if err := os.Mkdir(sidecarPath, 0o700); err != nil {
			t.Fatal(err)
		}
		if s, err := OpenOwned(ctx, dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if s != nil {
				_ = s.Close()
			}
			t.Fatalf("OpenOwned expected ErrUnsafeDiagnosticSidecar for directory, got %v", err)
		}
		if l, err := AcquireControllerOwnership(dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if l != nil {
				_ = l.Release()
			}
			t.Fatalf("AcquireControllerOwnership expected ErrUnsafeDiagnosticSidecar for directory, got %v", err)
		}
		if err := writeDiagnosticSidecar(sidecarPath, 0, 0, "attacker", "sid-direct"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) || !errors.Is(err, syscall.EISDIR) {
			t.Fatalf("writeDiagnosticSidecar expected ErrUnsafeDiagnosticSidecar+EISDIR, got %v", err)
		}
		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected no leaked OFD lock: held=%t err=%v", held, err)
		}
	})

	t.Run("non_regular_fifo", func(t *testing.T) {
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		sidecarPath := dbPath + ".owner.lock"

		if err := syscall.Mkfifo(sidecarPath, 0o600); err != nil {
			t.Fatal(err)
		}
		if s, err := OpenOwned(ctx, dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if s != nil {
				_ = s.Close()
			}
			t.Fatalf("OpenOwned expected ErrUnsafeDiagnosticSidecar for fifo, got %v", err)
		}
		if l, err := AcquireControllerOwnership(dbPath, "attacker"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) {
			if l != nil {
				_ = l.Release()
			}
			t.Fatalf("AcquireControllerOwnership expected ErrUnsafeDiagnosticSidecar for fifo, got %v", err)
		}
		if err := writeDiagnosticSidecar(sidecarPath, 0, 0, "attacker", "sid-direct"); !errors.Is(err, ErrUnsafeDiagnosticSidecar) || !errors.Is(err, syscall.ENXIO) {
			t.Fatalf("writeDiagnosticSidecar expected ErrUnsafeDiagnosticSidecar+ENXIO, got %v", err)
		}
		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected no leaked OFD lock: held=%t err=%v", held, err)
		}
	})

	t.Run("normal_lifecycle", func(t *testing.T) {
		assertSidecar := func(sidecarPath, wantOwner, wantSession string) {
			t.Helper()
			sfi, err := os.Lstat(sidecarPath)
			if err != nil {
				t.Fatalf("stat diagnostic sidecar %s: %v", sidecarPath, err)
			}
			if !sfi.Mode().IsRegular() || sfi.Mode().Perm() != 0o600 {
				t.Fatalf("unexpected sidecar mode %s (perm %#o), want regular 0600", sfi.Mode(), sfi.Mode().Perm())
			}
			nlink, ok := fileNlink(sfi)
			if !ok || nlink != 1 {
				t.Fatalf("unexpected sidecar nlink=%d ok=%t", nlink, ok)
			}
			data, err := os.ReadFile(sidecarPath)
			if err != nil {
				t.Fatalf("read sidecar %s: %v", sidecarPath, err)
			}
			fields := make(map[string]string)
			for _, line := range strings.Split(strings.TrimSpace(string(data)), "\n") {
				k, v, found := strings.Cut(line, "=")
				if !found {
					t.Fatalf("malformed diagnostic sidecar line %q", line)
				}
				fields[k] = v
			}
			if len(fields) != 4 {
				t.Fatalf("expected 4 diagnostic metadata fields, got %d (%v)", len(fields), fields)
			}
			if fields["owner_id"] != wantOwner {
				t.Fatalf("owner_id=%q, want %q", fields["owner_id"], wantOwner)
			}
			if fields["session_id"] != wantSession {
				t.Fatalf("session_id=%q, want %q", fields["session_id"], wantSession)
			}
			wantPID := fmt.Sprintf("%d", os.Getpid())
			if fields["pid"] != wantPID {
				t.Fatalf("pid=%q, want %q", fields["pid"], wantPID)
			}
			ts, err := time.Parse(time.RFC3339Nano, fields["acquired_at"])
			if err != nil || ts.IsZero() {
				t.Fatalf("invalid acquired_at=%q: %v", fields["acquired_at"], err)
			}
		}

		// Fresh diagnostic sidecar lifecycle.
		dir := t.TempDir()
		dbPath := filepath.Join(dir, "ledger.db")
		sidecarPath := dbPath + ".owner.lock"

		first, err := OpenOwned(ctx, dbPath, "owner-one")
		if err != nil {
			t.Fatalf("first OpenOwned: %v", err)
		}
		assertSidecar(sidecarPath, "owner-one", first.Lease().SessionID())
		assertStorageIntegrity(t, first)
		if err := first.Close(); err != nil {
			t.Fatalf("first Close: %v", err)
		}
		// Committed Release() closes the OFD lock descriptor and does not remove the diagnostic sidecar.
		if _, err := os.Lstat(sidecarPath); err != nil {
			t.Fatalf("expected diagnostic sidecar to remain after Release/Close: %v", err)
		}
		held, err := probeOwnershipHeld(dbPath)
		if err != nil || held {
			t.Fatalf("expected OFD lock dropped after Close: held=%t err=%v", held, err)
		}

		// Successor acquires cleanly over the existing single-link diagnostic sidecar.
		second, err := OpenOwned(ctx, dbPath, "owner-two")
		if err != nil {
			t.Fatalf("successor OpenOwned: %v", err)
		}
		assertSidecar(sidecarPath, "owner-two", second.Lease().SessionID())
		assertStorageIntegrity(t, second)
		if err := second.Close(); err != nil {
			t.Fatalf("second Close: %v", err)
		}

		// Independently pre-existing valid single-link diagnostic file with permissive 0644 mode.
		dir2 := t.TempDir()
		dbPath2 := filepath.Join(dir2, "ledger.db")
		sidecarPath2 := dbPath2 + ".owner.lock"
		if err := os.WriteFile(sidecarPath2, []byte("preexisting-diagnostic\n"), 0o644); err != nil {
			t.Fatal(err)
		}
		if err := os.Chmod(sidecarPath2, 0o644); err != nil {
			t.Fatal(err)
		}
		preFI, err := os.Lstat(sidecarPath2)
		if err != nil || preFI.Mode().Perm() != 0o644 {
			t.Fatalf("expected pre-existing 0644 sidecar before OpenOwned, got %v err=%v", preFI.Mode().Perm(), err)
		}
		third, err := OpenOwned(ctx, dbPath2, "owner-preexisting")
		if err != nil {
			t.Fatalf("preexisting OpenOwned: %v", err)
		}
		assertSidecar(sidecarPath2, "owner-preexisting", third.Lease().SessionID())
		assertStorageIntegrity(t, third)
		if err := third.Close(); err != nil {
			t.Fatalf("third Close: %v", err)
		}
		held2, err := probeOwnershipHeld(dbPath2)
		if err != nil || held2 {
			t.Fatalf("expected OFD lock dropped after third Close: held=%t err=%v", held2, err)
		}

		// Successor over the hardened pre-existing diagnostic file.
		fourth, err := OpenOwned(ctx, dbPath2, "owner-preexisting-next")
		if err != nil {
			t.Fatalf("preexisting successor OpenOwned: %v", err)
		}
		defer fourth.Close()
		assertSidecar(sidecarPath2, "owner-preexisting-next", fourth.Lease().SessionID())
		assertStorageIntegrity(t, fourth)
	})
}
