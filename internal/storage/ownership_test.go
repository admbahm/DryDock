package storage

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"testing"
	"time"
)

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

func TestOwnershipIdentity(t *testing.T) {
	ctx := t.Context()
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
			cmd := exec.CommandContext(limit, os.Args[0], "-test.run=^TestOwnershipHolderProcess$")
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
