# RecipeRepo

A home for Matt's and friends' and family's recipes. Every recipe is a plain
text file written in [Cooklang](https://cooklang.org/docs/spec/), so it reads
like a normal recipe and a computer can still turn it into ingredient lists,
timers and shopping lists.

You can use the collection in two ways:

- **The family recipe website** (run with CookCLI). Browse, cook and make a
  shopping list there. Edits you make on the website are saved to this
  collection automatically.
- **This page on GitHub.** Read any recipe here, or suggest a new recipe or a
  change. See [How to suggest a change on GitHub](#how-to-suggest-a-change-on-github).

## Where things are

| Folder | What goes in it |
| --- | --- |
| `Breakfast/` | Breakfast and brunch |
| `Dinner/` | Main dishes |
| `Sides/` | Side dishes and salads |
| `Soups/` | Soups and stews |
| `Desserts/` | Cakes, cookies and sweets |
| `Basics/` | Building blocks other recipes use: doughs, sauces, stocks |
| `config/aisle.conf` | Which grocery aisle each ingredient is in, for shopping lists |

A recipe is one file ending in `.cook`, named after the dish, for example
`Dinner/Sheet Pan Lemon Chicken.cook`. A picture of the dish uses the same name
with a picture ending: `Dinner/Sheet Pan Lemon Chicken.jpg`.

## How to read a recipe file

Open [Dinner/Sheet Pan Lemon Chicken.cook](Dinner/Sheet%20Pan%20Lemon%20Chicken.cook).
The start of it looks like this:

```
---
title: Sheet Pan Lemon Chicken and Potatoes
servings: 4
time: 1 hour
tags: [chicken, weeknight, one pan]
---

-- Everything roasts on one tray, so there is only one pan to wash.

= Potatoes

Heat the oven to 425°F (220°C).

Cut @baby potatoes{1.5%lb} in half and spread them cut side down on a
#sheet pan{}. Toss with @olive oil{2%tbsp} and @salt{1%tsp}, then roast
for ~{15%minutes}.
```

- **The part between the two `---` lines** is the recipe card: its title, how
  many people it serves, how long it takes, and tags for searching.
- **Each paragraph is one step.** Leave a blank line between steps.
- **`@` marks an ingredient**, with the amount in `{ }`:
  `@olive oil{2%tbsp}` means "2 tbsp of olive oil". The `%` separates the
  number from the unit. The website collects these into the ingredient list.
- **`#` marks a pan, pot or tool**: `#sheet pan{}`.
- **`~` marks a timer**: `~{15%minutes}`. The website turns it into a timer
  you can start.
- **`=` starts a section** of the recipe, such as "Potatoes" or "Sauce".
- **`--` starts a comment.** The rest of that line is a note for cooks reading
  the file and is not shown as part of the step.

## Cooklang cheat sheet

| You want | Write | Notes |
| --- | --- | --- |
| An ingredient | `@salt` | One word: no braces needed |
| An ingredient with a longer name | `@black pepper{}` | Two or more words: end with `{}` |
| An amount | `@eggs{3}` | |
| An amount with a unit | `@flour{125%g}` | `%` goes between number and unit |
| A fraction | `@milk{1/2%cup}` | Write `1/2`, not `½` |
| How to prepare it | `@onion{1}(finely chopped)` | Shown next to the ingredient |
| An amount that never scales | `@salt{=1%tsp}` | Stays the same when you double the recipe |
| An optional ingredient | `@?chives{1%tbsp}` | Left off the shopping list unless asked |
| Another recipe as an ingredient | `@./Basics/Pizza Dough{1}` | Path to the recipe, without `.cook` |
| A pan or tool | `#pot` or `#potato masher{}` | Same brace rule as ingredients |
| A timer | `~{25%minutes}` | Use a number: `~{1/2%hour}`, not `~{a while}` |
| A named timer | `~eggs{3%minutes}` | |
| A new step | *(a blank line)* | |
| A section heading | `= Sauce` | |
| A tip shown to the cook | `> Keeps for 3 days.` | On its own line |
| A comment, not shown | `-- note to self` | Runs to the end of the line |
| A hidden note in a step | `[- note -]` | |
| The recipe card | `---` lines at the top | `title`, `servings`, `time`, `tags` |

Common mistakes:

- Every `{` needs a `}` on the same line: `@salt{1%tsp}`, not `@salt{1%tsp`.
- A multi-word name needs braces: `@olive oil` gives you just "olive" followed
  by the word "oil".
- The recipe card must start **and** end with a `---` line.

The full rules are in the [Cooklang specification](https://cooklang.org/docs/spec/).

## How to suggest a change on GitHub

You need a free GitHub account. You do not need to install anything; it all
happens on this website. Nothing you do here changes the collection until Matt
accepts it, so you cannot break anything.

### Change an existing recipe

1. Open the recipe file on this page.
2. Click the **pencil icon** (✏️, "Edit this file") at the top right of the
   recipe. If GitHub asks you to **fork** the repository, click the green
   button: it makes your own copy to work in.
3. Make your change.
4. Click **Commit changes…** (or **Propose changes**). Write a short
   description, such as "Less salt in the lemon chicken". If you see a choice,
   pick **Create a new branch for this commit and start a pull request**.
5. On the next page click **Create pull request**, then **Create pull request**
   again.

### Add a new recipe

1. Open the folder it belongs in, for example `Soups`.
2. Click **Add file → Create new file**.
3. Type the name of the dish followed by `.cook`, for example
   `Tomato Soup.cook`.
4. Write the recipe. Copying the lemon chicken recipe and changing it is the
   easiest way to start.
5. Follow steps 4 and 5 above.

### Add a picture

1. Open the recipe's folder and click **Add file → Upload files**.
2. Name the picture exactly like the recipe, for example
   `Tomato Soup.jpg` next to `Tomato Soup.cook`.
3. Use `.jpg`, `.png`, `.webp`, `.gif` or `.avif`, at most 10 MB. iPhone
   `.heic` photos don't show in web browsers: export them as JPEG first.
4. Choose **Create a new branch … and start a pull request**, then
   **Propose changes** and **Create pull request**.

### The automatic check

Every pull request runs a check called **validate-recipes**. After a minute or
two you'll see either a green ✓ or a red ✗ near the bottom of the pull request.

If it shows a red ✗, click **Details**. The summary names the file, the line
and the problem, for example *"@salt{1%tsp" opens a { that is never closed*.
Open the file again with the pencil icon, fix it and commit. The check runs
again by itself.

The check blocks a pull request when a file **it adds or changes**:

- is not a recipe (`.cook`), menu (`.menu`), picture, settings (`.conf`) or
  notes (`.md`) file;
- is larger than 10 MB;
- is a shortcut (symbolic link) instead of a real file;
- has a name containing `< > : " / \ | ? *`, or ends with a space or a dot;
- has the same name as another file apart from capital letters
  (`Tacos.cook` and `tacos.cook`);
- has a recipe mistake that CookCLI finds.

Problems in recipes you did not touch are shown as warnings and do not block
your change.

## Shopping-list aisles

`config/aisle.conf` tells the shopping list which aisle each ingredient is in.
Each `[section]` is an aisle, with one ingredient per line. Other spellings of
the same ingredient go on the same line after `|`:

```
[produce]
onion | onions
```

Comments in this file start with `//`, not `#`. Ingredients that are not listed
appear under "other" on the shopping list.

Your own pantry (`config/pantry.conf`) stays on your computer and is not shared.
