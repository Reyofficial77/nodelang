use zed_extension_api::{self as zed, Result};

struct NodeLangExtension;

impl zed::Extension for NodeLangExtension {
    fn new() -> Self {
        Self
    }

    fn language_server_command(
        &mut self,
        _language_server_id: &zed::LanguageServerId,
        worktree: &zed::Worktree,
    ) -> Result<zed::Command> {
        if let Some(nodelang_bin) = worktree.which("nodelang") {
            return Ok(zed::Command {
                command: nodelang_bin,
                args: vec!["lsp".to_string()],
                env: Default::default(),
            });
        }

        if let Some(py3) = worktree.which("python3") {
            return Ok(zed::Command {
                command: py3,
                args: vec!["-m".to_string(), "nodelang".to_string(), "lsp".to_string()],
                env: Default::default(),
            });
        }

        if let Some(py) = worktree.which("python") {
            return Ok(zed::Command {
                command: py,
                args: vec!["-m".to_string(), "nodelang".to_string(), "lsp".to_string()],
                env: Default::default(),
            });
        }

        Err("NodeLang LSP requires `nodelang` or `python3`/`python` on PATH.".to_string())
    }
}

zed::register_extension!(NodeLangExtension);
