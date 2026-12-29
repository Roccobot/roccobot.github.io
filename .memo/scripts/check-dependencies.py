#!/usr/bin/env python3
"""Compares a repo's dependencies (its docs/Dependencies.json) with their latest published versions,
and says which ones to read for what is worth bringing in (the universal rule is in
rules/Roccobot.md of Roccobot/tools, 'Le dipendenze si seguono'). One script for every repo with a
register since 2026-10-15 (Rocco's answer F1a): until then Aomidori and AIV each kept a copy, and
Terramare and Arda had none. Run it from the repo's root, or name the root:

    python3 ../roccobot.github.io/.memo/scripts/check-dependencies.py [repo root]

The weekly workflow of this repo (.github/workflows/dependencies.yml) runs it for every repo that
calls it (docs/Workflow.md, '🔗 Il controllo settimanale delle dipendenze').

The version in use comes from where it is set: scripts/markdown/package.json for the npm
packages, Package.resolved for the Swift packages, what an `in_use` entry names (a pattern in
a file, such as a version catalogue, or a font file's own version), the register itself for
what was ported or followed. GitHub is read with `gh` (authenticated), npm with `npm view`, and
Google Fonts, the font files, Maven (Google and Central), Gradle, swift.org's list of Swift
releases (source `swift`) and Google's catalogue of the Android SDK packages, NDK and CMake
(source `android-sdk`), with `curl`. Nothing is changed:
after reading a newer version, its number goes in the register (or the manifest) by hand, in
the commit that brings in what was worth taking.

Since Linfa (2026-10-25, Rocco's answer A1 of 2026-10-16) it also says which dependencies have
stopped: an abandoned library never has a newer version, so the comparison alone always called it
current (the Material icons of AIV, still at 1.7.8 since February 2025). A dependency whose latest
version is older than STALE_DAYS is marked STALE, with the date of that version, until a newer one
appears or the register accepts it with `stale_accepted` (the date and the reason, written after
reading what is behind it). Fonts have no date here: a typeface is a finished drawing, and a year
without a release says nothing about its upkeep.
Since Soglia (2026-11-04, Rocco's choice Soglia-01) a newer version that changes only the third
number (15.0.2 to 15.0.3) is marked PATCH and waits: it is not worth a session of its own. It turns
NEW when it fixes a security flaw (`npm audit` on the manifest's lock for npm packages, the words of
a GitHub release's notes elsewhere) or when the version in use is more than PATCH_WAIT_DAYS old, so
patches are brought in at most every three months, or with the next newer version.
A project that publishes no GitHub release (FFmpeg, dav1d, libaom, x265, libpng, the packages of
PyPI) is read from the page or feed that lists its versions, with the source `listing`: `url`, and a
`pattern` whose groups `version` and `date` find each one. Such a list has no notes, so nothing there
tells a security fix: an entry whose patches must not wait says why in `patch_now`.
Exits 1 when something is newer or stale, 0 when everything is current or only patches wait.
Author: Rocco Casadei, a.k.a. Roccobot
"""
import base64
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()).resolve()
# A year without a release: Rocco's threshold for a library that may have been left behind.
STALE_DAYS = 365
# Soglia (2026-11-04, Rocco's choice Soglia-01): a version that changes only the third number waits,
# unless it fixes a security flaw, until the version in use is this old; then it is read with the rest.
PATCH_WAIT_DAYS = 90
SECURITY = re.compile(r'\bsecurity\b|vulnerab|\bCVE-\d', re.IGNORECASE)


def is_patch(current, published):
    """True when only the third number changes (15.0.2 to 15.0.3), on numbers of three parts or more."""
    a, b = current.lstrip('v').split('.'), published.lstrip('v').split('.')
    return (len(a) >= 3 and len(b) >= 3 and all(p.isdigit() for p in a + b)
            and a[:2] == b[:2] and a != b)


def numbers(version):
    """A version as its numbers, so that 1.10 comes after 1.9."""
    return tuple(int(n) for n in re.findall(r'\d+', version))


def mark(current, published, latest_date, current_date, security, stale_accepted, now):
    """The line's mark: NEW, PATCH (a patch that waits), STALE or ok. Dates may be None."""
    if current != published:
        if is_patch(current, published) and not security:
            since = current_date or latest_date
            if since is None or (now - since).days <= PATCH_WAIT_DAYS:
                return 'PATCH'
        return 'NEW'
    if latest_date is not None and (now - latest_date).days > STALE_DAYS and not stale_accepted:
        return 'STALE'
    return 'ok'


def iso(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00'))


def gh(path):
    return json.loads(subprocess.run(['gh', 'api', path], capture_output=True, text=True, check=True).stdout)


def npm_view(package):
    # npm, not urllib: the python.org builds of Python on macOS have no certificates of their own.
    return json.loads(subprocess.run(['npm', 'view', package, 'version', 'time', '--json'],
                                     capture_output=True, text=True, check=True).stdout)


def npm_latest(package):
    view = npm_view(package)
    return view['version'], iso(view['time'][view['version']])


def npm_flawed(manifest):
    """The packages `npm audit` reports for a manifest, read from its lock file alone."""
    folder = (ROOT / manifest).parent
    if not (folder / 'package-lock.json').exists():
        return set()
    done = subprocess.run(['npm', 'audit', '--package-lock-only', '--json'], cwd=folder,
                          capture_output=True, text=True)
    try:
        return set(json.loads(done.stdout).get('vulnerabilities', {}))
    except json.JSONDecodeError:
        return set()


MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()


def listing_date(text):
    """The day of a listing's date, however it is written: 2026-11-20T02:16:00Z, 26-Dec-2026,
    Tue, 22 Dec 2026. None when it holds no date."""
    found = re.search(r'(\d{4})-(\d\d)-(\d\d)', text or '')
    if found:
        year, month, day = (int(n) for n in found.groups())
    else:
        found = re.search(rf"(\d{{1,2}})[- ]({'|'.join(MONTHS)})[- ](\d{{4}})", text or '')
        if not found:
            return None
        year, month, day = int(found[3]), MONTHS.index(found[2]) + 1, int(found[1])
    return datetime(year, month, day, tzinfo=timezone.utc)


def listed(pattern, text):
    """The versions a listing shows, each with its date."""
    return {found['version']: listing_date(found.groupdict().get('date'))
            for found in re.finditer(pattern, text)}


def listing_latest(dependency, text):
    versions = listed(dependency['pattern'], text)
    if not versions:
        # A page that changed its form must not read as a newer version, nor as none.
        raise SystemExit(f"{dependency['url']} shows no version that matches the register's pattern")
    newest = max(versions, key=numbers)
    return newest, versions[newest]


def released(dependency, version):
    """When the version in use came out, where a source says it cheaply; None elsewhere."""
    try:
        if dependency['source'] == 'npm':
            return iso(npm_view(dependency['package'])['time'][version])
        if dependency['source'] == 'github-release':
            for tag in (f'v{version}', version):
                try:
                    return iso(gh(f"repos/{dependency['repo']}/releases/tags/{tag}")['published_at'])
                except subprocess.CalledProcessError:
                    continue
        if dependency['source'] == 'listing':
            return listed(dependency['pattern'], fetch(dependency['url']).decode()).get(version)
    except (KeyError, subprocess.CalledProcessError):
        pass
    return None


def release_mentions_security(dependency):
    """Whether the latest GitHub release's notes speak of a security fix."""
    if dependency['source'] != 'github-release':
        return False
    return bool(SECURITY.search(gh(f"repos/{dependency['repo']}/releases/latest").get('body') or ''))


def last_commit_date(repo, path):
    return iso(gh(f'repos/{repo}/commits?path={path}&per_page=1')[0]['commit']['committer']['date'])


def file_version(repo, path):
    text = base64.b64decode(gh(f'repos/{repo}/contents/{path}')['content']).decode()
    if path.endswith('.json'):
        version = json.loads(text)['version']
    else:
        match = re.search(r'@version\s+(\S+)', text)
        version = match[1] if match else '?'
    return version, last_commit_date(repo, path)


def fetch(url, head=False):
    # curl, not urllib, for the same reason as npm above. A desktop Chrome, as
    # the feedback documents' feedback-emoji.py asks Google Fonts: the version is in the files' addresses.
    agent = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36'
    # Up to six tries, each waiting twice as long (1 to 32 s): Maven Central answers 429 (too
    # many requests) to about one call in three from a shared address, and serves the same file
    # a moment later. curl's own --retry gave up too soon.
    for attempt in range(6):
        done = subprocess.run(['curl', '-sfL', '-A', agent] + (['-I'] if head else []) + [url], capture_output=True)
        if done.returncode == 0:
            return done.stdout
        time.sleep(2 ** attempt)
    raise SystemExit(f'{url} did not answer after six tries')


def last_modified(url):
    # The last header of the chain: a redirect has its own, and the file's comes after it.
    dates = re.findall(r'^last-modified:\s*(.+?)\s*$', fetch(url, head=True).decode(), re.IGNORECASE | re.MULTILINE)
    return parsedate_to_datetime(dates[-1]) if dates else None


def google_fonts_latest(family):
    match = re.search(r'fonts\.gstatic\.com/s/[a-z]+/(v\d+)/', fetch(f'https://fonts.googleapis.com/css2?family={family}').decode())
    return match[1] if match else '?'


def font_version(data):
    """The number of a TrueType font's version string (name ID 5), read without fontTools."""
    tables = int.from_bytes(data[4:6], 'big')
    for index in range(tables):
        entry = data[12 + 16 * index:28 + 16 * index]
        if entry[:4] != b'name':
            continue
        start = int.from_bytes(entry[8:12], 'big')
        count, strings = int.from_bytes(data[start + 2:start + 4], 'big'), start + int.from_bytes(data[start + 4:start + 6], 'big')
        for record in range(count):
            platform, _, _, name, length, offset = (int.from_bytes(data[start + 6 + 12 * record + 2 * k:start + 8 + 12 * record + 2 * k], 'big') for k in range(6))
            if name == 5:
                raw = data[strings + offset:strings + offset + length]
                text = raw.decode('utf-16-be') if platform in (0, 3) else raw.decode('latin-1')
                match = re.search(r'\d+\.\d+', text)
                return match[0] if match else text
    return '?'


# A pre-release is skipped unless the entry follows that channel too ("channel": "any"), on Maven
# and on GitHub releases; a nightly build never counts, not even there.
PRERELEASE = re.compile(r'[-.](alpha|beta|rc|dev|snapshot|m\d)', re.IGNORECASE)
NIGHTLY = re.compile(r'nightly', re.IGNORECASE)
MAVEN = {'google': 'https://dl.google.com/android/maven2', 'central': 'https://repo1.maven.org/maven2'}


def newest_release(releases):
    """The newest GitHub release, pre-releases included, drafts and nightly builds left out
    (CraftLook takes every renderer at its latest version, betas too: Rocco, 2026-11-22).
    None when every release read is a draft or a nightly: the caller then reads releases/latest."""
    return next((r for r in releases if not r.get('draft') and not NIGHTLY.search(r['tag_name'])), None)


def maven_latest(dependency):
    group, artifact = dependency['coordinates'].split(':')
    base = f"{MAVEN[dependency['repository']]}/{group.replace('.', '/')}/{artifact}"
    versions = re.findall(r'<version>([^<]+)</version>', fetch(f'{base}/maven-metadata.xml').decode())
    if dependency.get('channel') != 'any':
        versions = [version for version in versions if not PRERELEASE.search(version)]
    if not versions:
        return '?', None
    # The date of the version's .pom, not of maven-metadata.xml: Central rewrites the metadata
    # whenever it likes (read on 2026-10-25: Gson's was a day old, its last release much older).
    return versions[-1], last_modified(f'{base}/{versions[-1]}/{artifact}-{versions[-1]}.pom')


def swift_latest(releases):
    """The newest Swift release in swift.org's list and its date. Since Vedetta-Swift (2026-11-08):
    the toolchain and its SDK for Android have no GitHub release to read, and their tag
    (swift-6.4.2-RELEASE) is not the bare number the register keeps, which is the list's `name`."""
    newest = max(releases, key=lambda release: release['date'])
    return newest['name'], iso(newest['date'] + 'T00:00:00Z')


ANDROID_REPOSITORY = 'https://dl.google.com/android/repository/'


def android_sdk_latest(package, catalogue, dated=None):
    """The newest stable version of a package of Google's Android SDK catalogue (`ndk`, `cmake`)
    and the date of its Linux archive. Since Scandaglio (2026-11-18, Rocco's approval of the card that
    the 1.8.5 of AIV opened): the NDK and CMake that build AIV's native code come from
    `sdkmanager`, which neither Maven nor GitHub lists, so nothing followed them. Only the stable
    channel counts (`channel-0`); versions compare number by number, so 30.0.16248370 beats 29.x."""
    found = []
    pattern = r'<remotePackage path="' + re.escape(package) + r';([^"]+)">(.*?)</remotePackage>'
    for version, body in re.findall(pattern, catalogue, re.S):
        if 'ref="channel-0"' not in body:
            continue
        archive = re.search(r'<url>([^<]*linux[^<]*)</url>', body)
        found.append((numbers(version), version,
                      archive[1] if archive else None))
    if not found:
        return '?', None
    _, version, archive = max(found)
    dated = dated or last_modified
    return version, dated(ANDROID_REPOSITORY + archive) if archive else None


def in_use(dependency, manifests, resolved):
    if 'font' in dependency.get('in_use', {}):
        return font_version((ROOT / dependency['in_use']['font']).read_bytes())
    if 'in_use' in dependency:
        match = re.search(dependency['in_use']['pattern'], (ROOT / dependency['in_use']['file']).read_text())
        return match[1] if match else '?'
    if dependency['source'] == 'npm':
        return manifests[dependency['manifest']]['dependencies'][dependency['package']]
    if 'resolved' in dependency:
        return resolved[dependency['resolved']]
    return dependency['version']


def latest(dependency):
    """The latest published version and its date (None where a date says nothing: the fonts)."""
    source = dependency['source']
    if source == 'npm':
        return npm_latest(dependency['package'])
    if source == 'github-file':
        return file_version(dependency['repo'], dependency['path'])
    if source == 'github-release':
        release = None
        if dependency.get('channel') == 'any':
            release = newest_release(gh(f"repos/{dependency['repo']}/releases?per_page=30"))
        if release is None:
            release = gh(f"repos/{dependency['repo']}/releases/latest")
        return release['tag_name'].lstrip('v'), iso(release['published_at'])
    if source == 'github-commit':
        commit = gh(f"repos/{dependency['repo']}/commits?path={dependency['path']}&per_page=1")[0]
        return commit['sha'][:7], iso(commit['commit']['committer']['date'])
    if source == 'google-fonts':
        return google_fonts_latest(dependency['family']), None
    if source == 'font-file':
        return font_version(fetch(dependency['url'])), None
    if source == 'maven':
        return maven_latest(dependency)
    if source == 'gradle':
        current = json.loads(fetch('https://services.gradle.org/versions/current'))
        return current['version'], datetime.strptime(current['buildTime'], '%Y%m%d%H%M%S%z')
    if source == 'swift':
        return swift_latest(json.loads(fetch('https://www.swift.org/api/v1/install/releases.json')))
    if source == 'android-sdk':
        return android_sdk_latest(dependency['package'], fetch(ANDROID_REPOSITORY + 'repository2-3.xml').decode())
    if source == 'listing':
        return listing_latest(dependency, fetch(dependency['url']).decode())
    raise SystemExit(f'unknown source: {source}')


def main():
    register = json.loads((ROOT / 'docs/Dependencies.json').read_text())['dependencies']
    manifests = {d['manifest']: json.loads((ROOT / d['manifest']).read_text()) for d in register if 'manifest' in d}
    pins = json.loads((ROOT / 'Package.resolved').read_text())['pins'] if (ROOT / 'Package.resolved').exists() else []
    resolved = {pin['identity']: pin['state'].get('version', '') for pin in pins}
    flawed = {}
    now = datetime.now(timezone.utc)
    newer, waiting, stale = [], [], []
    for dependency in register:
        current, (published, date) = in_use(dependency, manifests, resolved), latest(dependency)
        patch = current != published and is_patch(current, published)
        security, current_date = False, None
        if patch:
            if dependency['source'] == 'npm':
                # A dependency read by a pattern names its manifest there.
                manifest = dependency.get('manifest') or dependency['in_use']['file']
                if manifest not in flawed:
                    flawed[manifest] = npm_flawed(manifest)
                security = dependency['package'] in flawed[manifest]
            else:
                security = 'patch_now' in dependency or release_mentions_security(dependency)
            current_date = released(dependency, current)
        found = mark(current, published, date, current_date, security, 'stale_accepted' in dependency, now)
        when = f', {date:%Y-%m-%d}' if date else ''
        note = ''
        if found == 'NEW':
            newer.append(dependency['name'] + (' (security)' if security else ''))
        elif found == 'PATCH':
            waiting.append(dependency['name'])
        elif found == 'STALE':
            stale.append(dependency['name'])
        elif date is not None and (now - date).days > STALE_DAYS:
            note = f"  [stale, accepted: {dependency['stale_accepted']}]"
        print(f"{found:5} {dependency['name']}: {current} -> {published}{when}  ({dependency['into']}){note}")
    if newer:
        print('\nTo read for what is worth bringing in: ' + ', '.join(newer))
    if waiting:
        print(f'\nPatches that wait (no security fix, version in use under {PATCH_WAIT_DAYS} days old): ' + ', '.join(waiting))
    if stale:
        print(f'\nNo release for more than {STALE_DAYS} days, to read for whether they are still kept: ' + ', '.join(stale))
    if newer or stale:
        sys.exit(1)


if __name__ == '__main__':
    main()
