//! Scratch checkouts for running a check outside an agent's own worktree: a merge to verify before an agent gets it,
//! the finished peers' combined tree, a bisection step after integration.
//!
//! They are made next to the agents' worktrees (`<run>/wt/.scratch/`) rather than in the system's temporary folder,
//! so a check finds its tools exactly as it does for the agents: a `node_modules` or a virtual environment in a parent
//! folder, a version file, a config. The dependency folders git ignores (`node_modules`, `.venv`, `venv`) are linked
//! in from the repository's own checkout or from an agent's worktree that has them, since a fresh checkout has none
//! and a check that can't find its tools would report a regression nobody made.

use std::path::{Path, PathBuf};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicU64, Ordering};

use concord_git::Repo;

/// Folders a project's checks need that git never checks out.
pub const DEP_DIRS: &[&str] = &["node_modules", ".venv", "venv"];

static WT_ROOT: OnceLock<PathBuf> = OnceLock::new();

/// Places this process's scratch checkouts beside the agents' worktrees of `run_dir`.
pub fn set_run_dir(run_dir: &Path) {
    let _ = WT_ROOT.set(run_dir.join("wt"));
}

/// A detached checkout of one revision, removed when dropped.
pub struct Scratch {
    repo: Repo,
    path: PathBuf,
    links: Vec<PathBuf>,
}

impl Scratch {
    pub fn add(repo: &Repo, rev: &str, tag: &str) -> Result<Self, String> {
        static SEQ: AtomicU64 = AtomicU64::new(0);
        let name = format!(
            "concord-{tag}-{}-{}",
            std::process::id(),
            SEQ.fetch_add(1, Ordering::Relaxed)
        );
        let path = match WT_ROOT.get() {
            Some(wt) => wt.join(".scratch").join(name),
            None => std::env::temp_dir().join(name),
        };
        if let Some(parent) = path.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        let p = path.to_string_lossy().into_owned();
        repo.git(&["worktree", "add", "--detach", "--quiet", &p, rev])
            .map_err(|e| e.to_string())?;
        let links = link_deps(repo, &path);
        Ok(Scratch {
            repo: repo.clone(),
            path,
            links,
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for Scratch {
    fn drop(&mut self) {
        // The links go first, so nothing below ever reaches the folders they point to.
        for l in &self.links {
            let _ = std::fs::remove_file(l);
        }
        let _ = self
            .repo
            .git(&["worktree", "remove", "--force", &self.path.to_string_lossy()]);
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

/// Where a dependency folder can come from: the repository's own checkout first, then the agents' worktrees.
fn dep_sources(repo: &Repo) -> Vec<PathBuf> {
    let mut out = vec![repo.root().to_path_buf()];
    if let Some(wt) = WT_ROOT.get()
        && let Ok(rd) = std::fs::read_dir(wt)
    {
        let mut dirs: Vec<PathBuf> = rd
            .flatten()
            .map(|e| e.path())
            .filter(|p| p.is_dir() && p.file_name().is_some_and(|n| n != ".scratch"))
            .collect();
        dirs.sort();
        out.extend(dirs);
    }
    out
}

fn link_deps(repo: &Repo, checkout: &Path) -> Vec<PathBuf> {
    let mut links = Vec::new();
    let sources = dep_sources(repo);
    for dir in DEP_DIRS {
        let target = checkout.join(dir);
        if target.symlink_metadata().is_ok() {
            continue; // tracked, or already there
        }
        let Some(src) = sources.iter().map(|s| s.join(dir)).find(|p| p.is_dir()) else {
            continue;
        };
        let src = std::fs::canonicalize(&src).unwrap_or(src);
        #[cfg(unix)]
        if std::os::unix::fs::symlink(&src, &target).is_ok() {
            links.push(target);
        }
        #[cfg(not(unix))]
        let _ = src;
    }
    links
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::process::Command;

    fn git(dir: &Path, args: &[&str]) {
        let ok = Command::new("git")
            .args(["-c", "user.name=t", "-c", "user.email=t@t"])
            .args(args)
            .current_dir(dir)
            .status()
            .unwrap();
        assert!(ok.success(), "git {args:?}");
    }

    #[test]
    fn a_scratch_checkout_links_the_repos_dependency_folders_and_leaves_them_alone_when_removed() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().join("repo");
        std::fs::create_dir_all(root.join("node_modules/pkg")).unwrap();
        std::fs::write(root.join("node_modules/pkg/index.js"), "x").unwrap();
        std::fs::write(root.join(".gitignore"), "node_modules/\n").unwrap();
        std::fs::write(root.join("a.txt"), "a").unwrap();
        git(&root, &["init", "-q"]);
        git(&root, &["add", "-A"]);
        git(&root, &["commit", "-qm", "init"]);
        let repo = Repo::open(&root).unwrap();
        let path;
        {
            let s = Scratch::add(&repo, "HEAD", "test").unwrap();
            path = s.path().to_path_buf();
            assert!(path.join("a.txt").exists());
            assert_eq!(
                std::fs::read_to_string(path.join("node_modules/pkg/index.js")).unwrap(),
                "x"
            );
        }
        assert!(!path.exists(), "scratch checkout left behind");
        assert!(
            root.join("node_modules/pkg/index.js").exists(),
            "the linked folder was deleted"
        );
    }
}
