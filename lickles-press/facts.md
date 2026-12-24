---
# The only source of facts for every press draft. Read by check.py and press.py.
#
# Fill a value only from what Lickles confirms in writing (email or WhatsApp is
# fine; keep the message). Leave "" until then. A draft that uses a blank fact
# stays at WAIT and cannot be rendered, so nothing goes out with a guess.
#
# Plain words, no em dashes, no health or nutrition claims (check.py enforces
# the blog's banned list here too). Links are full https:// addresses.

company:
  name: Lickles
  founded_year: ""
  city: ""                # where Lickles is based
  website: ""             # https://...
  instagram: ""           # https://www.instagram.com/...
  one_line: ""            # what Lickles is, one sentence, in her words
  boilerplate: ""         # the "About Lickles" paragraph, 40 to 70 words

founders:
  - name: ""
    role: ""              # for example: Founder and CEO
    background: ""        # what she did before Lickles, one or two sentences
    hometown: ""          # for regional papers

story:
  why_started: ""         # why she started Lickles, two or three sentences
  milestone: ""           # one real moment worth telling: first order, first platform, first city
  what_next: ""           # where Lickles goes from here

quotes:                   # her own words, approved by her before use
  founder_pre_air: ""     # about going on the show (used only if the contract allows talking before airing)
  founder_post_air: ""    # after the episode
  founder_t30: ""         # a month later
  founder_story: ""       # about the brand, with no mention of the show

products:                 # names as printed on the pack
  - name: Lickles Roasted Makhana
    flavours: ""          # as printed, for example: Peri Peri, Cream and Onion
  - name: Lickles Brown Rice Chips
    flavours: ""

sold_on: ""               # the apps and sites she wants named, for example: Blinkit, Swiggy Instamart and Zepto

shark_tank:
  season: ""              # the season number only, for example: 6
  air_date: ""            # as it should read, for example: 12 January 2027
  air_time: ""            # for example: 8 pm
  where_to_watch: ""      # channel and app, as the show announces them
  can_announce_before_air: ""   # yes or no: what her contract with the show allows before airing
  embargo_until: ""       # when outlets may publish, for example: 8 pm IST, 12 January 2027
  outcome_public: false   # set to true only after the episode has aired
  outcome: ""             # a phrase that follows "Lickles", for example: closes a deal with two Sharks
  sharks_in_deal: ""      # names, only if there was a deal

numbers:                  # figures she allows in press. stage: any, or post-air (only after airing)
  cities_live:
    value: ""
    what: "cities where Lickles can be ordered on quick commerce apps"
    stage: any
  after_air_figure:
    value: ""
    what: ""              # what the figure counts, for example: orders in the week after the episode
    stage: post-air

press_contact:
  name: ""
  role: ""
  email: ""
  phone: ""

photos: ""                # https:// link to a shared folder of press photos (packs and founder)
---

# Facts for the Lickles press drafts

Send these questions to the Lickles CEO. Copy each answer into the front matter above, word for word where it is a quote. Nothing goes to any outlet until the answers that draft needs are in.

## The show (ask first)

1. **What does your contract with Shark Tank India allow you to say before the episode airs?** Can you say you will appear? Can you give the air date? Can you send an embargoed release to journalists? (`shark_tank.can_announce_before_air`, `embargo_until`)
2. **When does the episode air, at what time, and where?** (`season`, `air_date`, `air_time`, `where_to_watch`)
3. **After it airs: what was the outcome, in one phrase, and which Sharks were in the deal?** Only after airing. (`outcome`, `sharks_in_deal`, then set `outcome_public: true`)

## The brand

4. Which year did Lickles start, and in which city?
5. In one sentence, what is Lickles?
6. The "About Lickles" paragraph you want at the end of every release (40 to 70 words). If there is none, we draft one for you to approve.
7. Your website and Instagram links.
8. Product names and flavours exactly as printed on the packs.
9. Which apps and sites should we name as places to buy?

## You and the story

10. Your name and title as it should be printed.
11. What did you do before Lickles?
12. Why did you start it? Two or three sentences, in your words.
13. One real moment from the journey worth telling: the first order, the first platform, the first city.
14. Where does Lickles go from here?
15. Your hometown, for local papers.
16. A quote about the brand (no mention of the show), and a quote about going on the show. We will draft options for you to edit if that helps.

## Numbers

17. In how many cities can people order Lickles today?
18. After the episode: one figure you are happy to share (orders, new cities, new stores), and what it counts.

Only figures you approve go in. We never estimate or round a number for you.

## Contact and photos

19. Who should journalists contact (name, title, email, phone)?
20. A shared folder of press photos: packs on a plain background, and you. Your own photos only.
