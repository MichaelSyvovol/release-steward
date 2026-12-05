set -e
git init -q .
git config user.email t@t.t; git config user.name t
mkdir -p .claude-plugin
printf "{\n  \"name\": \"demo\",\n  \"description\": \"d\"\n}\n" > .claude-plugin/plugin.json
git add -A; git commit -qm init
