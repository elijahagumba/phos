<img src=".github/assets/cover.png" width="100%" alt="Broken, or tampered with? A dotted line, what the gauge says, stays flat. A red line, what is really happening, climbs away from it.">

# Phos

It is three in the morning at a water works. The pressure drops. The screen says something unusual has happened.

It does not say the one thing you need to know. **Is it broken, or is someone doing this?**

Get it wrong one way and you shut down a plant for nothing. Get it wrong the other way and an attack is waved through as a bad valve.

Phos is research into answering that question.

## The bet

Most security tools try to notice more things. I am betting that noticing more is not the answer. **Understanding how everything is connected is.**

A plant is one connected machine. When a pump slows, the pressure falls, and then the flow. That order is physics, and physics does not lie. A person can change what one gauge says. It is much harder to change what everything around it says as well.

<img src=".github/assets/how.png" width="100%" alt="Two pictures side by side. Broken: the pump slows, then the pressure falls, then the flow falls. Tampered with: the pump slows and the flow falls, and the pressure really fell too, in red, but its gauge stays flat, as a dotted line. That gauge has stopped agreeing.">

So I do not ask whether a reading looks odd. I ask whether the readings still agree with each other.

## What it can do

**Atlas** is the system I am building. It reads what a plant records, learns how its parts move together, and points to where they have stopped agreeing. It shows at most eight alerts a shift, because that is about what a person can read.

<img src=".github/assets/result.png" width="100%" alt="52 attacks on a real test rig. Atlas caught 36. The best of four older methods, which were allowed more alerts, caught 20. The best of four newer AI models, with the same alert limit, caught 13. This is a practice score. Atlas had already seen this data, and nobody outside has checked it.">

- **It catches more than the systems I tried it against.** 36 of 52 attacks, against 20 and 13.
- **It is hard to fool.** I went into every one of those attacks and replaced the readings that had moved with ones that looked normal. It still caught 33.
- **On simulated plants it named the lying reading** in 146 of 150 tests, and never blamed the wrong one. A later, harder set was less clean: 5 of its 11 catches pointed at a different reading.

## What it cannot do yet

The question at the top of this page.

<img src=".github/assets/not-yet.png" width="100%" alt="Has the plant changed, or is a reading wrong? Atlas was right 58% of the time. Always saying a reading is wrong scores 70%. So it cannot tell yet. December 2026, 137 events, all on simulated plants.">

Atlas can tell that something is wrong. It cannot yet tell you which kind of wrong. When the plant really had changed, it still blamed a reading 37 times out of 41. And a gauge that has simply broken disagrees with its neighbours just as a tampered one does. So I am starting with the part that can be solved first: naming which reading is false, even while the plant really is breaking down.

You should also know that:

- Atlas has **never run in a working plant.** Everything here comes from test rigs, public recordings and simulations.
- It still raises **too many alarms** for a real control room.
- **Nobody outside has checked** these results. I would like someone to.

## Why I publish the failures

Because you would find them anyway, and because a system that people's water and power might one day depend on should not have secrets about where it breaks. Every number on this page can be run again from the code here and public data. The tests that failed sit next to the ones that passed.

## Try it

**You are the attacker. Try to fool it.** Three lines open a simulated power station in your browser, with the real Atlas watching it. You need [uv](https://docs.astral.sh/uv/). Everything runs on your own machine, and nothing is sent anywhere.

```bash
git clone https://github.com/elijahagumba/phos
cd phos
uv run phos demo
```

<img src=".github/assets/demo.gif" width="100%" alt="The demo running. Someone presses the exhaust heat gauge. The number people see climbs away from the truth. Atlas notices after 40 seconds and blames the right gauge.">

**What is going on**

1. **Sixteen gauges tell the people running the power station what is happening.** Heat, speed, voltage and so on. If a gauge lies, they make the wrong decision.
2. **You press any gauge, in any order.** The number people see starts to drift. The station itself carries on as before.
3. **Atlas isn't told.** It sees the same false number they do.
4. **Atlas has to say which gauge is lying.** It checks each one against the other fifteen. A power station can't make the same power with the exhaust 160 degrees hotter, so the story stops adding up.

**How to read the screen**

| You see | It means |
|---|---|
| White dots | What people see |
| Red line | What is really happening. Atlas never sees this |
| Grey line | What Atlas expects, worked out from the other gauges |
| Dashed box | The gauge you changed |
| White box | The gauge Atlas blames |

If the white box is your dashed box, it caught you. If it's somewhere else, it blamed the wrong gauge. If ten minutes pass in the station and there is no white box, you fooled it. One second on the screen is one minute in the station.

**You will win sometimes.** I changed a gauge 512 times. Atlas caught 364, blamed the wrong gauge 61 times, and missed 87. Then press "Break the generator". Nobody is lying, something is really broken, and Atlas still blames an honest gauge. It got that wrong all 32 times I tried. That is the problem I am working on now.


## Talk to me

If you have ever stood in a control room wondering which it was, I would like to hear how you decided. That conversation is worth more to me than anything else right now.

[elijahagumba.research@proton.me](mailto:elijahagumba.research@proton.me)

## Look closer

| Page | What is in it |
| --- | --- |
| [How it works, in detail](TECHNICAL.md) | The method, every main result, and how to run it |
| [What I know](FINDINGS.md) | Everything measured so far, including what failed |
| [What I don't know](RESEARCH.md) | The open questions, most important first |
| [The experiments](experiments/) | Each one, with the prediction written down before it ran |
| [Notes in plain English](notes/README.md) | The whole story, told without the maths |

---

Phos is independent research by [Elijah Agumba Edoigiawerie](https://github.com/elijahagumba), built with AI tools. There is no company, product or customer yet.

Free for research, teaching and personal use. Commercial use needs a [licence](LICENSE).
