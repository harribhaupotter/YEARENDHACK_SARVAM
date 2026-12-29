import { Config } from '@remotion/cli/config';
import { globSync } from 'node:fs';
import { homedir } from 'node:os';
// Use the browser Playwright already installed, if there is one, instead of downloading another.
const shell = globSync(homedir() + '/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell')[0];
if (shell) Config.setBrowserExecutable(shell);
Config.setVideoImageFormat('jpeg'); Config.setJpegQuality(95); Config.setConcurrency(8); Config.setOverwriteOutput(true);
