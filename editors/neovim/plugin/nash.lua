-- Neovim 0.8+. Set vim.g.nash_path when `nash` is not on $PATH.
vim.api.nvim_create_autocmd("FileType", {
  pattern = "nash",
  callback = function(args)
    local cmd = vim.g.nash_path or "nash"
    if vim.fn.executable(cmd) == 0 then
      vim.notify_once("nash: '" .. cmd .. "' not found, no language server", vim.log.levels.WARN)
      return
    end
    local file = vim.api.nvim_buf_get_name(args.buf)
    vim.lsp.start(
      { name = "nash", cmd = { cmd, "--lsp" }, root_dir = vim.fn.fnamemodify(file, ":p:h") },
      { bufnr = args.buf }
    )
  end,
})
