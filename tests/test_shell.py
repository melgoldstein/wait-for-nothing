import pytest

from wait_for_nothing.shell import Unclear, look_ups, only_looks, split

LOOKS = [
    "tail -n 5 a.log; tail -c +10 b.log",
    "printf x; ls",
    "nice -n 5 cat a.py",
    "column -t a.py",
    "ls -la",
    'cd /repo && grep -rn "a\\|b" src --include=*.py | head -20',
    "sed -n '10,80p' a.py",
    "find . -name '*.py' -not -path './x/*' | xargs grep -l foo",
    "find . -name '*.go' -exec grep -l foo {} \\;",
    "git log --oneline -5; git diff HEAD~1 -- a.py",
    "git -C /repo status",
    "cat a.py 2>/dev/null || cat b.py",
    "grep -n foo a.py 2>&1 | sort | uniq -c",
    'for f in a b; do echo "== $f"; cat $f; done',
    "awk 'NR==3' a.py",
    "timeout 10 cat a",
    "echo 'a > b; rm -rf x'",
    "python --version",
    "ls # x; rm y",
    "VAR=1 ls",
    "LC_ALL=C GIT_PAGER=cat git log",
    "sed -n '55p;107p;186,215p' a.py",
    "sed -n -e 5p -e '7,9p' a.py",
    "sed -nE '/^def (a|b)/,/^$/{=;p}' a.py",
    "sed 's|a/b|c|g; s/x/y/2; $d' a.py",
    "sed ':a;N;$!ba;s/\\n/ /g' a.py",
    "awk '/class|def/ {print $1\"|\"$2}' a.py",
    "awk -F: -v n=3 'NR==n || $1 ~ /a|b/' a.py",
    "git --no-pager -c color.ui=never diff",
    "git remote -v",
    "git remote show origin",
    "git stash list",
    "git tag -l 'v1*'",
    "pip list",
    "ls | xargs -n 1 cat",
    "ls | xargs -P 4 -I{} cat {}",
    "command ls",
    "/usr/bin/ls > /dev/stderr",
    "cat a |& grep b",
    "date +%s",
    "sort -k1,1 -u a",
    "uniq -c a",
    "xxd a",
    "awk '/\"/ {print $2}' a.py",
    "awk '{print $1} # don\"t > x' a.py",
    "find . -name a | xargs sed -n 5p",
    "find . -name a | xargs grep -l foo",
    "A=1; cat $A",
    "wc -l a.py",
    "sha256sum a.py",
    "nl a.py | cut -f1 | tr a b",
    "diff a.py b.py",
    "git blame a.py",
    "git grep foo",
    "git ls-files",
    "git ls-tree HEAD",
    "rg foo src",
    "tree -L 2",
    "if test -f a; then cat a; elif test -f b; then cat b; else ls; fi",
    "while test -f a; do ls; done",
    "until ! test -f a; do ls; done",
    "{ ls; time cat a; }",
    "awk '/[a-z\"]/ {print $1}' a.py",
]
CHANGES = [
    # waiting for time to pass
    "sleep 60; tail -2 build.log",
    "tail -f a.log",
    "timeout 5 tail -5F a.log",
    "tail --follow=name a.log",
    # plain changes
    "git add a.py",
    "git commit -m x",
    "git reset --hard",
    "git apply a.patch",
    "git merge b",
    "git branch -v new",
    "make",
    "tox",
    "npm test",
    "npx x",
    "kill 5",
    "chmod +x a",
    "ls > out.txt",
    "ls > /tmp/x",
    'ls > ""',
    "rm -rf build",
    "sed -i 's/a/b/' a.py",
    "sed -Ei 's/a/b/' a.py",
    "sed -n 'w out.txt' a.py",
    "sed 's/a/b/w out.txt' a.py",
    "echo hi > a.txt",
    "echo hi >> a.txt",
    "cat a &> b",
    "cat > a.py <<'EOF'\nx\nEOF",
    "pytest -q",
    "python -c 'print(1)'",
    "find . -name '*.pyc' -delete",
    "find . -name '*.pyc' -exec rm {} +",
    "git checkout a.py",
    "git stash",
    "git branch new",
    "grep -l foo * | xargs rm",
    "cat $(touch x)",
    'cat "$(touch x)"',
    "cat `touch x`",
    "ls & rm x",
    "ls; rm x",
    "ls\nrm x",
    "ls && (rm x)",
    "sort -o a a",
    "awk '{print > \"x\"}' a",
    "awk 'BEGIN{system(\"rm x\")}'",
    "sudo rm x",
    "env A=1 rm x",
    "diff <(ls) b",
    "cat 'open",
    "tee x",
    "unknown-program",
    # a script of the project with the name of a reader
    "./test",
    "script/test",
    "cd /repo && bin/test",
    # readers that can write or start something
    "sort -uo a a",
    "sort --output=a a",
    "sort --compress-program=./x a",
    "uniq a b",
    "uniq - b",
    "xxd a b",
    "xxd -r a",
    "date -s 2020-01-01",
    "date 01010000",
    "hostname new",
    "tree -o x",
    "less a",
    "file -C -m a",
    "rg --pre ./x a",
    "ag --pager ./x a",
    "pip install x",
    "pip list --log x",
    # sed
    "sed --in-place s/a/b/ a",
    "sed -n -i.bak 5p a",
    "sed -f x.sed a",
    "sed 's|a|b|w out.txt' a",
    "sed 's|.*|rm x|e' a",
    "sed '1e rm x' a",
    "sed -n -e'w out.txt' a",
    "sed --expression='w out.txt' a",
    "sed -n 'wout.txt' a",
    "sed -n '/x/!w out.txt' a",
    "sed -n '5p;w out.txt' a",
    "sed 's/a/b/Mw out.txt' a",
    "sed",
    # awk
    "awk -f x.awk a",
    "awk -i inplace '{print}' a",
    "awk --include=inplace '{print}' a",
    "awk '{print | \"sh\"}' a",
    "awk -v c='tee x' '{print | c}' a",
    "awk '{print $1/2 | c; x = 3/4}' a",
    "awk '{print |& \"tee x\"}' a",
    "awk 'BEGIN{\"rm x\" | getline}'",
    "awk '{@f()}' a",
    """awk '{gsub(/"/, ""); print > "clean.txt"}' a""",
    """awk '/"/ {system("rm x")}' a""",
    """awk '{x = "/"; print > "a/b"}' a""",
    """awk '/[/"]/ {print > "x"} /"/' a""",
    """awk '# "\n{print > "x"}' a""",
    # git
    "git tag v1",
    "git remote add a b",
    "git remote -v add a b",
    "git diff --output=x",
    "git diff --ext-diff",
    "git grep -nO./x a",
    "git -c diff.external=./x diff",
    "git -c core.pager=./x log",
    "git --exec-path=./x log",
    "GIT_EXTERNAL_DIFF=./x git diff",
    "GIT_PAGER=./x git log",
    "PATH=./x:$PATH ls",
    "env PATH=./x ls",
    # find and other starters
    *(f"find . {option} x" for option in ("-ok", "-okdir", "-execdir", "-fprint", "-fprint0", "-fprintf", "-fls")),
    "find . -exec cat {} ';' -exec rm {} ';'",
    "echo a | xargs git",
    "echo a | xargs git branch",
    "echo a b | xargs uniq",
    "git stash show -p --output=x",
    "FILE=a.py",
    "A=1 B=2",
    "find . -exec find x -exec rm {} ';'",
    "env -u cat rm a",
    "xargs -E cat rm",
    "timeout 5",
    # the shell itself
    "cat a#b; rm x",
    "echo ${ rm a; }",
    "echo ${x:- # }; rm a",
    'echo "${x:=1}"',
    "echo $'a\\'b'; rm a # '",
    "echo x >&2out.txt",
    "command " * 3000 + "rm x",
]


@pytest.mark.parametrize("line", LOOKS)
def test_look_ups_are_seen(line):
    assert only_looks(line)


@pytest.mark.parametrize("line", CHANGES)
def test_everything_else_counts_as_a_change(line):
    assert not only_looks(line)


def test_split_resolves_quotes_and_redirects():
    parts = split('a \'b c\' "d\\"e" f\\ g 2>&1 >out <in | h; i')
    assert [p.words for p in parts] == [["a", "b c", 'd"e', "f g"], ["h"], ["i"]]
    assert [p.writes for p in parts] == [["out"], [], []]


def test_a_backslash_in_double_quotes_protects_four_signs():
    assert split(r'echo "a\$b\`c\\d\e"')[0].words == ["echo", r"a$b`c\d\e"]


def test_long_lines_are_read():
    assert not only_looks("echo " + "x" * 300_000 + "; rm a")
    assert only_looks("command " * 3000 + "ls")


@pytest.mark.parametrize("line", ["a 'b", 'a "b', "a $(b)", "a `b`", "a <<X\nX", "a & b", "a >"])
def test_unclear_lines_are_refused(line):
    with pytest.raises(Unclear):
        split(line)


@pytest.mark.parametrize(
    ("line", "count"),
    [
        ("cat a.py", 1),
        ("cat a.py | grep x | head -5", 1),
        ("cd /repo && cat a.py; echo ---; grep -n 'a;b' c.py", 2),
        ("cat a.py || cat b.py\nls", 3),
        ("cd /repo; pwd", 0),
        ("printf '%s' x; cat a.py", 1),
        ("cat a.py |\n  grep x", 1),
        ("cat a.py \\\n  | head", 1),
        ("find . -name a -exec grep x {} \\; 2>/dev/null | head", 1),
        ("# list files\nls", 1),
        ("for f in a b; do cat $f; done", 1),
        ("if [ -f a ]; then cat a; fi", 1),
        ("LC_ALL=C grep -n foo a.py", 1),
        ('grep "a;b;c" x.py', 1),
        ("(cat a; cat b) | sort", 2),
    ],
)
def test_counts_the_look_ups_of_a_line(line, count):
    assert look_ups(line) == count
