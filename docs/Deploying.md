# Deploying a site

`python roci.py deploy` builds your site and runs one or more shell commands
defined in `site.yml`. A named **target** describes a destination and the command
that uploads files there. You can deploy the same site to production, a preview
server, or several destinations in one invocation.

Rocinante supplies the build and command runner. Install your upload tool,
prepare the destination, and configure its authentication separately. Deployment
commands run with the permissions and environment of the user running roci.py.

## Configure your first target

Add a `deploy` section to `site.yml`. This example uploads to a web server using
`rsync` over SSH:

```yaml
url: https://example.com
base_path: ""

deploy:
  default: [production]
  targets:
    production:
      description: Public website
      command: 'rsync -avz "{output}/" user@example.com:/var/www/site/'
```

Replace the domain, SSH account, and destination directory with your own. The
remote directory should be served by your web server. The trailing slash in
`"{output}/"` tells `rsync` to copy the contents of the generated directory.
Quote the placeholder so paths containing spaces work.

Before deploying, make sure SSH authentication works and the account can write
to the destination. Credentials belong in your upload tool's normal
configuration or environment, rather than in committed site configuration.

The example copies new and changed files but leaves old remote files in place.
If you want an exact mirror, `rsync --delete` also removes remote files missing
from the build; use it only with a destination dedicated to this site.

## Check, preview, and deploy

```bash
python roci.py check
python roci.py deploy production --dry-run
python roci.py deploy production
```

`check` builds and checks internal links. `deploy` does not perform this link
audit automatically, so resolve errors before uploading.

`--dry-run` prints the fully substituted command for each selected target. It
does **not** build the site, run the upload tool, contact the destination, or
verify credentials. Use it to confirm the selected target, paths, and commands.

The final command builds the site and executes the upload. Ordinary deployment
builds exclude drafts and future posts. Afterward, open the public site and
check its navigation, assets, and a few articles.

## Choose targets

```bash
# Use the targets listed in deploy.default
python roci.py deploy

# Choose one target explicitly
python roci.py deploy production

# Run named targets in the given order
python roci.py deploy preview production

# Run every target in configuration order
python roci.py deploy --all
```

`deploy.default` is a list of target names. Set it to `[]` if you prefer to
choose a destination every time. With no target arguments and no defaults,
`deploy` lists the configured targets without uploading anything. An unknown
target name is an error. `--all` takes precedence over target arguments and
the default list.

For a simple target, the value can be a command string instead of a mapping:

```yaml
deploy:
  default: []
  targets:
    production: 'rsync -avz "{output}/" user@example.com:/var/www/site/'
```

## Deploy to a different URL or subdirectory

A target can override `url` and `base_path` without changing the normal site's
configuration:

```yaml
deploy:
  default: [production]
  targets:
    production:
      command: 'rsync -avz "{output}/" user@example.com:/var/www/site/'
    preview:
      description: Preview under /preview
      url: https://example.com
      base_path: /preview
      command: 'rsync -avz "{output}/" user@example.com:/var/www/preview/'
```

This assumes the preview destination is served at
`https://example.com/preview/`. `url` supplies the origin; `base_path` supplies
the subdirectory. Keep the subdirectory out of `url` to avoid duplicating it in
generated links.

Targets with either override receive their own build under
`.roci/deploy/<target>/`. Their commands receive that directory as `{output}`.
Targets without overrides share one normal build in the configured output
directory, `_site/` by default. Multiple destinations can therefore use different
canonical URLs and asset paths in the same deploy invocation.

To audit a preview target's URL settings before deploying:

```bash
python roci.py check --url https://example.com --base-path /preview
python roci.py deploy preview --dry-run
python roci.py deploy preview
```

Deploy itself does not accept `--url` or `--base-path`; configure these on the
target. A preview destination still uses normal publication rules and excludes
drafts and future posts.

## Command placeholders and environment

| Placeholder | Value |
| --- | --- |
| `{output}` | Absolute directory containing this target's built files |
| `{target}` | Target name, such as `production` |
| `{url}` | Effective site origin, including any target `url` override |

Commands run through the shell from the site root. They inherit the current
environment and also receive `ROCI_OUTPUT`, `ROCI_TARGET`, and `ROCI_URL`, with
the same values as the placeholders above. `{url}` and `ROCI_URL` do not append
`base_path`.

For a longer upload sequence, put it in a script and call that script from the
target:

```yaml
deploy:
  targets:
    production:
      command: 'bash scripts/publish.sh "{output}" "{target}"'
```

The script can read its arguments or the `ROCI_*` environment variables. Literal
braces inside a command must be doubled as `{{` and `}}` because roci.py applies
Python string formatting before starting the shell. This also applies to shell
expressions such as `${NAME}`, which must be written `${{NAME}}` in a command
string. A separate script avoids that escaping inside the script itself.

## Reuse an existing build

```bash
python roci.py build
python roci.py deploy production --no-build
```

`--no-build` uses the existing configured output for targets without URL
overrides. It does not check whether that output is current or whether it
contains drafts. Use it only after reviewing the exact build you intend to
upload. It does not use the local server's `.roci/serve/` output.

Targets with `url` or `base_path` overrides still rebuild into their separate
deployment directories, even with `--no-build`.

## Failures and multiple destinations

By default, a failed upload command stops deployment and returns that command's
nonzero exit status. Targets that already succeeded are not rolled back.

```bash
python roci.py deploy preview production --keep-going
```

`--keep-going` continues to subsequent targets after an upload command fails.
Check the reported failures: currently, after continuing through the loop,
roci.py returns success even if an upload failed. This flag does not suppress
configuration or build errors. For automation that must fail on an unsuccessful
upload, use the default behavior or invoke each target separately.

If deployment cannot find the upload tool, install it in the environment where
you run roci.py. If authentication or file permissions fail, inspect the upload
tool's error output. A successful local build does not verify remote access.
See [Troubleshooting](Troubleshooting.md) for missing content and asset problems,
and [Configuration](Configuration.md) for site URL settings.
