# PHOS

## The bet

Most security tools try to catch more things that look wrong.

PHOS is betting on something different: **the stronger system is not the one that notices more. It is the one that understands how everything is connected, and why things move together.**

Understand that, and you can answer the question that matters most when something goes wrong:

> **Is this broken, or has someone tampered with it?**

---

## What that means in a real plant

Picture a water treatment works at three in the morning. A pump's pressure drops.

Most tools today say *"something unusual happened."* That leaves the person on shift with the hard part. Is it a worn-out valve? A planned maintenance job? Or someone interfering with the system? Get it wrong one way and a plant shuts down for nothing. Get it wrong the other way and an attack gets waved through as a fault.

Everything in a plant is connected. When a pump slows, the flow after it slows too. When a tank fills, its level rises. These connections follow physics, and physics does not lie.

- **When something breaks,** the connections bend the way physics says they should. A failing valve shows up downstream, in the order you would expect.
- **When someone tampers,** the connections stop adding up. A reading says the flow went up, but the pump never changed. Nature cannot produce that. A person can.

That difference is what PHOS is built to see.

```mermaid
flowchart TD
    A["Something changes in the plant"] --> B{"Do the connections<br/>still add up?"}
    B -->|"Yes. They bent the way<br/>physics says they should"| C["Something broke or is being serviced.<br/>Send maintenance."]
    B -->|"No. They contradict<br/>each other"| D["Nature cannot do this.<br/>Someone may be tampering."]
```

## The same idea, for people

Organisations are connected too: people, their accounts, their computers, the systems they use, and the colleagues who work like them.

When someone gets promoted, the way they work changes, and it changes in a way that makes sense. When an account is stolen, it changes in a way that does not fit anyone's real working life.

## Two engines, one idea

| | What it watches | The question it answers |
| --- | --- | --- |
| **Atlas** | Industrial plants: water, energy, manufacturing | Is this machine broken, or has it been tampered with? |
| **Sentiel** | Organisations: people and their accounts | Is this person's work changing naturally, or has their account been taken over? |
| **PHOS Intelligence** *(planned, not built)* | Both together | Is one story unfolding across the office and the plant at the same time? |

---

## Where it honestly stands

PHOS is an independent research project, built by one researcher using AI tools. There is no company, no product and no customer yet.

**What has been shown so far**

- On computer-simulated plants, when one reading was being faked, Atlas pointed to the right one in 146 of 150 tests, and never blamed the wrong one.
- Of 80 simulated attacks, including 40 disguised as routine maintenance, not one was waved through as maintenance.

**What has not been shown yet**

- Atlas has never run on a real, working plant. Everything above comes from simulations and public test data.
- On real test data, it still raises far too many alarms for a control room to live with.
- Sentiel finds one of the two insiders in the public test data it is checked against. It is not ready yet.
- Nobody outside the project has checked these results.

## How the work is done

PHOS publishes what failed, not just what worked. Every number here can be rerun from this repository, and the experiments that did not work stay on the record next to the ones that did. A project that shows its failures is easier to trust than one that hides them.

## Talk to us

**If you have ever stood in a control room wondering whether something was broken or tampered with,** I would like to hear how you decided. That conversation matters more to PHOS than anything else right now.

[elijahagumba.research@proton.me](mailto:elijahagumba.research@proton.me)

---

**For researchers:** the full technical record, every measurement, the methods and how to run the code are in [TECHNICAL.md](TECHNICAL.md), with the findings in [FINDINGS.md](FINDINGS.md) and the open questions in [RESEARCH.md](RESEARCH.md).

Research pre-release. Never run on a live plant. Free to use for research, education and personal experiments; commercial use needs a licence ([PolyForm Noncommercial 1.0.0](LICENSE)).
