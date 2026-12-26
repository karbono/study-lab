# The first repository

A Git repository is a folder with history. Inside it lives `.git`, which you do not edit by hand. Outside it are your files. git init creates that history in the current folder. If the folder already has files, init does not include them: it only prepares the place. You have to add them and commit them. Until the commit, the file is on disk and not in the history.

The short flow is always the same. You write the file. git add leeme.txt copies that version into the index, the staging area. git commit stores the index as a snapshot with a message. The message in this exercise is exactly note-1. It is not decoration: the check looks for that text in git log. A different message, even a better written one, does not match.

The practice machine may have no author name configured. Without one, the commit refuses. Passing -c user.name=Study and -c user.email=study@study.invalid on the commit itself sets the author for that one command and does not change the global configuration. The exercise then does not depend on a previous git config.

Work inside ~/study-lab/tienda. The Git checks look at that folder, not at your home. If you commit somewhere else, the file can be right and the log of tienda still empty. mkdir -p and cd make the place obvious. Moving the folder aside at the start means repeating the exercise does not mix old commits with the new one.

## How to do it

Create leeme.txt with the word Academia, initialise the repository, and commit with the message note-1.

```sh
mkdir -p ~/study-lab/tienda
cd ~/study-lab/tienda
printf '%s\n' Academia > leeme.txt
git init
git add leeme.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-1
```

## Typical mistakes

Committing without add: Git says there is nothing to commit, or it commits an empty index. Committing in the parent directory and leaving tienda as a folder without .git. Changing the message. Forgetting the newline does not break this file, but printf with %s and \n leaves a clean line that contains can look for.

## How to check

git -C ~/study-lab/tienda log --oneline must show note-1. git -C ~/study-lab/tienda ls-files must show leeme.txt. cat of the file shows Academia. If log says this is not a repository, init happened in another folder.

# The commit history

Each commit points at the previous one. The second does not replace the first: it cites it. git log shows them from newest to oldest. That is why an exercise that asks for the message note-2 still sees note-1 further down. Deleting the first commit to "leave only the second" rewrites history and is not needed. Add another commit on top.

The index is the list of what will enter the next commit. A new file does not enter on its own. If you create precio.txt and commit without add, that commit repeats the previous one and the file stays untracked. git status would say so, but its text changes with the language of the machine. Do not trust a check to a sentence in English or in Spanish. Trust it to the message, which you choose, and to ls-files, which lists paths.

Make the two commits in order. First leeme.txt with note-1. Then precio.txt with the text 12 and the message note-2. Then log contains both messages and it shows that you know how to add a change after the first one. A single commit with both files and the message note-2 would also leave note-2 in the log, but it would not show the second step. Keep the order.

The content of precio.txt is the line 12. The check looks for that text in the file, not in the message. You can have the right commit and an empty file if you added before writing. Write, add, and then commit.

## How to do it

Two commits in ~/study-lab/tienda. The second message is note-2 and the file precio.txt contains 12.

```sh
printf '%s\n' 12 > precio.txt
git add precio.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-2
```

That assumes note-1 is already done in that folder. If you start from zero, repeat the leeme.txt commit first.

## Typical mistakes

A single commit with both files and a message other than note-2. Adding an empty precio.txt. Making the second commit outside tienda. Amending the first with --amend and losing note-1: you do not need to amend. The second commit is a new commit.

## How to check

git -C ~/study-lab/tienda log must include note-2 and note-1 in separate commits. cat ~/study-lab/tienda/precio.txt must show 12. If log only has note-1, the second commit was not made. If the file shows something else, you wrote after adding or you never saved.

# Branches

A branch is a name that points at a commit. It is not a copy of the folder. master or main, depending on the version and the configuration, point at the commit you are on at the start. git checkout -b taller creates the name taller and places you on it. From then on, new commits move taller and leave the previous branch where it was.

The name this exercise asks for is exactly taller. git branch lists the local names. The active line carries an asterisk. The check looks for the text taller, so the asterisk does not get in the way. A translated name or a capital letter does not match.

Creating the branch does not create a commit. If you have just run init and there is no commit yet, checkout -b may still create the branch on recent versions, but the safe order is to commit first and branch afterwards. Then taller points at a real commit and not at an unborn branch. The message can be note-1. This exercise's check looks at the branch, not at the message, but the commit avoids a failure on old Git.

Switching branch with half-done work can be refused if the files would clash. There is no clash here: you create the branch just after the commit, with a clean tree. You do not need to stash.

## How to do it

Commit a file and create the branch taller.

```sh
git checkout -b taller
git branch
```

git branch must list taller. The rest of the repository is prepared as in the first chapter, inside ~/study-lab/tienda.

## Typical mistakes

Creating the branch in another folder. Calling it taller-1 or Taller. Staying on master and believing the name exists because you thought of it: if you did not run checkout -b or branch, it is not there. Deleting .git and running init again, so the branch is gone even though the file remains.

## How to check

git -C ~/study-lab/tienda branch must contain taller. If the command says this is not a repository, there is no .git in that folder. If it lists master or main and not taller, the branch was not created or it was created in another clone.

# Tags

A tag is a fixed name for a commit. A branch moves when you commit. A lightweight tag does not. That is why it marks the version you want to remember: v1 keeps pointing at the same commit even if you later make more. git tag v1 puts that tag on the commit you are on. git tag with nothing else lists the tags. The check looks for v1 in that list.

The tag is not the commit message. You can have the message note-1 and the tag v1 at the same time. The message does not need to say v1. You also do not need an annotated tag, the kind that asks for another message: the lightweight one is enough and its name shows up the same way in git tag.

Put the tag after the commit. If you put it before you have a commit, Git has nothing to point at. The order is init, add, commit, tag. If you repeat the exercise, an existing tag v1 refuses to move without -f. Because the solution can move the folder aside and start over, you do not need to force it. Forcing a tag in a shared repository rewrites what other people have already seen. Here the repository is for practice and it is born again.

The name is v1, in lowercase, with the digit. V1 is not the same name. Tags treat capitals as different. You can have several tags on the same commit: v1 and a second trial tag live together. This exercise only looks at v1. Do not delete the others if they were already there, and you do not need to create them. A lightweight tag has no message of its own. If someone asked you to record who placed it and when, that would be git tag -a, which is not used here because the name alone already identifies the practice version.

## How to do it

Commit in ~/study-lab/tienda and tag that commit.

```sh
git tag v1
git tag
```

## Typical mistakes

Creating a branch named v1 instead of a tag. git branch would list v1 and git tag would not. Writing a message and forgetting the name. Tagging in the directory that is not tienda. Writing v1 in the file and not in Git: the file is not the list of tags.

## How to check

git -C ~/study-lab/tienda tag must print v1. git -C ~/study-lab/tienda log -1 --oneline confirms there is a commit that tag can point at. If tag prints nothing, the tag is not there. If it prints something else, the name is not the one that was asked for.

# A secret in the history

A secret in a file is not fixed only by deleting it from disk if it already entered a commit. git log -p shows the patch of every commit. The text is still there even when today's file no longer has it. That is why this incident asks for two things: that notas.txt does not contain pista-roja, and that no patch in the log contains it. The simple way to satisfy both is never to commit it. Write the file already clean and make a single commit.

The good file is one line: precio 12. The starting file also brings the line pista-roja. Replace the whole file, do not try to comment the line out. Git does not understand comments inside a txt. Then init, add, and commit with the message note-clean. If you committed the clue earlier, move the practice repository aside before starting clean. Revoke and replace any real credential that was exposed. Local history changes do not affect copies held by others.

You do not need a second commit that "fixes" the first. That second commit leaves the secret in the first, and log -p shows it. --amend is only fit if the bad commit has not left your machine and you rewrite that single commit. It is easier not to create it.

The file check is independent of the log check. You can have a clean file and a dirty history, or the reverse if someone writes the line again after the commit. Both have to be clean at the same time.

## How to do it

Leave notas.txt with only precio 12 and commit that content with note-clean, without having committed the forbidden line first.

```sh
mkdir -p ~/study-lab
backup=$(mktemp -d ~/study-lab/previous.XXXXXXXX) &&
for item in tienda; do
  if [ -e "$HOME/study-lab/$item" ] || [ -L "$HOME/study-lab/$item" ]; then
    mv -- "$HOME/study-lab/$item" "$backup/"
  fi
done
mkdir -p ~/study-lab/tienda
printf '%s\n' 'precio 12' > ~/study-lab/tienda/notas.txt
cd ~/study-lab/tienda
git init
git add notas.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-clean
```

## Typical mistakes

Committing the starting file and then deleting the line in a second commit. Leaving the word in a commit message: the log would show it too. Replacing the line with another one that still contains those letters. Committing outside tienda, so the log of the practice folder does not have note-clean.

## How to check

cat ~/study-lab/tienda/notas.txt shows precio 12 and does not show pista-roja. git -C ~/study-lab/tienda log -p does not contain pista-roja and does contain note-clean. If the patch shows it, that history will not do: move the folder aside and repeat the clean commit.

# The Dockerfile

A Dockerfile is an image recipe. Each instruction creates a layer. FROM picks the base. Here the base is python:3-alpine, a Python 3 on a small base. The patch version is left unpinned on purpose: the exercise grades the text of the recipe, not one particular build. WORKDIR /app is the working folder inside the image. COPY leeme.txt /app/leeme.txt puts that file from your context into the image. The context is the folder you build from. If leeme.txt is not there, COPY fails. CMD is what runs when the container starts, if nobody passes another command.

This exercise leaves the recipe written. Building the image is the next chapter, because building needs Docker and, the first time, a download of the base. The recipe can already be reviewed on its own. The check looks for two literal lines: FROM python:3-alpine and COPY leeme.txt /app/leeme.txt. A different base or a COPY with another destination does not match.

CMD cannot be a program that exits at once if you later want to see the container running. python3 -c with time.sleep and a large number keeps the process alive without opening a port and without depending on a system sleep, which some minimal images do not have. The process costs almost nothing. Stopping the container is docker rm -f, not killing Python by hand on the host.

Write the Dockerfile in ~/study-lab/tienda, next to leeme.txt. A Dockerfile in your home is not the practice one even when the text is right.

## How to do it

leeme.txt contains Academia. The Dockerfile copies that path and waits with Python.

```dockerfile
FROM python:3-alpine
WORKDIR /app
COPY leeme.txt /app/leeme.txt
CMD ["python3", "-c", "import time; time.sleep(10**9)"]
```

## Typical mistakes

FROM with a long version tag the statement does not ask for. COPY of a file that is not named leeme.txt. CMD with a print that exits: the image builds and the container stops at once. Saving the recipe as dockerfile in lowercase: on Linux the name matters, and the tool looks for Dockerfile unless you tell it otherwise. This exercise uses the name Dockerfile.

## How to check

The file ~/study-lab/tienda/Dockerfile contains the two lines, as written. cat and a search for FROM python:3-alpine and for COPY leeme.txt /app/leeme.txt are enough. docker build is not required to accept the recipe. Starting it is checked in the next chapter.

# A running container

An image is the recipe already built. A container is a process of that image, with its own working filesystem. docker build -t academia-nota . builds in the Dockerfile's folder and names the image academia-nota. docker run -d --name academy-nota --network none academia-nota creates the container named academy-nota, leaves it in the background, and gives it no network. -d does not mean the inner program lives forever: it means the Docker client does not stay attached. If CMD exits, the container stops anyway.

The name academy-nota is the one the check looks at, both in docker ps and when it inspects the container. A similar name does not count. If it already exists from an earlier attempt, run refuses. docker rm -f academy-nota before run frees the place. Removing the container does not remove the image. You can run again without building, unless you changed the Dockerfile: then you have to build again.

--network none avoids publishing ports. This exercise does not serve a web page. It only needs a running process. time.sleep inside Python does that. docker ps lists the ones that are running. A stopped one shows in docker ps -a and does not meet the running state.

Building needs the Docker daemon to answer and, if the base is not on the machine, to be able to download it. If Docker is missing, the application will say so: there is no stand-in that pretends to be the container. Do not call the exercise done because the Dockerfile exists. The previous chapter already covered the recipe.

## How to do it

Build and start academy-nota from ~/study-lab/tienda.

```sh
cd ~/study-lab/tienda
docker build -t academia-nota .
docker rm -f academy-nota >/dev/null 2>&1 || true
docker run -d --name academy-nota --network none academia-nota
```

## Typical mistakes

run without -d and believing the blocked terminal is the failure. A CMD that prints and exits, so ps does not show it. Building in a folder with no Dockerfile. Confusing the image academia-nota with the container academy-nota. Check that NetworkMode is none with docker inspect.

## How to check

docker ps --format '{{.Names}}' must include academy-nota. docker inspect -f '{{.State.Running}}' academy-nota must say true. If it says false, the process ended: look at CMD. If ps does not know the name, run never created that container.

# Compose with the wrong name

Compose describes services in a file and starts them together. The project name shows up in docker compose ls. Here the project is called academia because the file says name: academia. Without that key, Compose uses the folder name, which changes depending on where you copy it. Fixing it in the file keeps the check stable.

The incident includes a compose.yaml file that names the web service container academy-old. Change its active name to academy-web. You can explain the change in a comment. Check which name Docker uses after starting the project.

The image is python:3-alpine and the command is the same long Python sleep, so the container stays running. docker compose up -d reads the file and starts. -d gives the terminal back. If the project was already created with the old name, bringing it down first avoids two containers. docker compose down identifies resources by project and service. Keeping name: academia and service web lets it remove the previous container even after changing container_name. Check that this is the practice project first.

The file is named compose.yaml and lives in ~/study-lab/tienda. Passing -f with the path avoids depending on the current folder. Even so, a build context, if there were one, would be relative to the file. This incident does not build: it uses the public image and a command.

## How to do it

Replace the container name and start the project academia.

```yaml
name: academia
services:
  web:
    image: python:3-alpine
    container_name: academy-web
    command: ["python3", "-c", "import time; time.sleep(10**9)"]
```

Then: docker compose -f ~/study-lab/tienda/compose.yaml up -d

## Typical mistakes

A common mistake is renaming the service instead of the container. Another is forgetting the project name and letting Compose derive it from the directory. If the terminal keeps showing logs, check whether you started the project in detached mode.

## How to check

Check that docker compose ls shows academia and docker compose ps shows academy-web running. If it is missing, check the directory from which you ran the command and review the logs of the web service. Before starting the service again, use docker compose config to review the names that Compose resolved from the YAML.

# Publishing the version

Publishing joins the three pieces. The code is in Git, with a commit whose message is publish-1 and a tag v1. There is a local remote, a bare repository in ~/study-lab/bare.git, and the tienda clone has it as origin. git push -u origin HEAD copies the current branch there. You do not need a server on the network: a local path is a real remote. git remote -v shows origin and that path. The check looks for the word origin.

The image and the container are part of the publication too. The Dockerfile is the one from the recipe chapter. compose.yaml declares the project academia and the container academy-pub, so it does not clash with academy-web from another exercise. You build the image academia-pub and leave that container running, with no network, with the Python sleep. Removing a container of the same name first means repeating the solution does not fail halfway.

The order that does not trip over itself is: files, commit, tag, remote, push, build, run. The push needs the commit. The tag needs the commit. The build needs the Dockerfile and leeme.txt. The run needs the image. If you push too early, Git will say there is nothing to send or that there is no branch.

Preserve previous work. Move tienda and the bare.git remote into a backup directory before starting again. That way you can inspect the commits of each attempt later.

## How to do it

Inside ~/study-lab/tienda: leeme.txt, Dockerfile, and compose.yaml with container_name academy-pub. Commit publish-1, tag v1, remote origin toward ~/study-lab/bare.git, and push. Then docker build -t academia-pub . and docker run -d --name academy-pub --network none academia-pub.

```sh
git init --bare ~/study-lab/bare.git
git remote add origin ~/study-lab/bare.git
git push -u origin HEAD
```

Those three commands come after the commit, in the tienda folder.

## Typical mistakes

Tagging before committing. Adding the remote and not pushing: remote -v still shows origin, so the remote check can pass while the shared copy was never updated. This exercise puts the push in the solution so the publication is real; the automatic check looks at the tag, the message, the remote, and the container. A container_name that is still academy-web mixes two exercises. Building with an empty context, without leeme.txt, and watching COPY fail.

## How to check

git -C ~/study-lab/tienda log shows publish-1. git tag shows v1. git remote -v shows origin. docker inspect of the container academy-pub says it is running. The Dockerfile contains FROM python:3-alpine. If the push says rejected or no such remote, the bare repository does not exist or the remote was added in another folder.
