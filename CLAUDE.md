# kevinraymond.me

Kevin's personal site. Plain HTML on GitHub Pages; pushing to `main` puts it live in a few minutes.

- Add a post: write a draft `.md` outside this folder, run `python3 build.py post draft.md`. The draft format is at the top of `build.py`.
- Add a page: `python3 build.py page draft.md` (`--nav` also puts it in the top menu).
- Remove a post: `python3 build.py remove SLUG`.
- `posts.json` is the list of posts. The lists in `index.html` and `blog.html` and the post sidebars are built from it, so change it there and run `python3 build.py`.
- Everything here is public, drafts included. Keep drafts out of the repo.
- Show Kevin the finished text and get his go-ahead before pushing a post.
- Keep the late-90s look: no frameworks, one stylesheet. Shop and trade posts usually go on knockingtin.com.
