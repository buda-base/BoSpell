# README

<h1 align="center">
  <br>
  <a href="https://openpecha.org"><img src="https://avatars.githubusercontent.com/u/82142807?s=400&u=19e108a15566f3a1449bafb03b8dd706a72aebcd&v=4" alt="OpenPecha" width="150"></a>
  <br>
</h1>

## BoSpell

BoSpell is the model and rules behind the Tibetan spell checker: a byT5 corrector, a dictionary check, and a set of particle rules.

## Owner(s)

Owner: Dharmaduta, for the [Buddhist Digital Resource Center (BDRC)](https://www.bdrc.io/).

Maintainer: [@tenzinyonten](https://github.com/tenzinyonten)


## Table of contents
<p align="center">
  <a href="#project-description">Project description</a> •
  <a href="#who-this-project-is-for">Who this project is for</a> •
  <a href="#project-dependencies">Project dependencies</a> •
  <a href="#instructions-for-use">Instructions for use</a> •
  <a href="#contributing-guidelines">Contributing guidelines</a> •
  <a href="#additional-documentation">Additional documentation</a> •
  <a href="#how-to-get-help">How to get help</a> •
  <a href="#terms-of-use">Terms of use</a>
</p>
<hr>

## Project description
With BoSpell you can find and fix spelling mistakes in Tibetan text, from Python, the command line, or a REST API.

The pipeline has three parts:
- **Model.** A byT5 sequence-to-sequence model ([BDRC/tibetan-byt5-v12b](https://huggingface.co/BDRC/tibetan-byt5-v12b)) proposes corrections, sentence by sentence.
- **Guards.** A hunspell-bo dictionary check rejects a suggestion that is not a real word and a swap of one real word for another.
- **Particle rules.** The `tibetan-particles` package fixes the genitive, agentive, quote, inclusive, ending, question, la-don, connective, converb and indefinite particles from the final letter of the syllable before them, including syllables with a second suffix ད (ད་དྲག).

The review web app lives in a separate repository, [BoSpell-web](https://github.com/buda-base/BoSpell-web).


## Who this project is for
This project is intended for developers and researchers who want to spell-check Tibetan text, train or evaluate the model, or reuse the particle rules.


## Project dependencies
Before using BoSpell, ensure you have:
* python 3.10 or newer
* [hunspell](https://hunspell.github.io/) and the [hunspell-bo](https://github.com/eroux/hunspell-bo) dictionary, for the dictionary guards
* a Hugging Face token (`HF_TOKEN`) with access to the model


## Instructions for use
Get started with BoSpell by installing both packages from a clone of this repository.


### Install BoSpell
1. Clone the repository and install the packages.

    ```
    pip install -e packages/tibetan-particles -e .
    ```

2. The particle rules use [Botok](https://github.com/OpenPecha/botok), which is installed with `tibetan-particles`.


### Configure BoSpell
1. Set your Hugging Face token: `export HF_TOKEN=...`
2. Point BoSpell at the dictionary: `export TISPELL_HUNSPELL_DIC=/path/to/hunspell-bo/bo` (the path without `.dic`). Nothing is bundled, because the dictionary lives in its own repository.

Model weights and datasets are not stored in git. The model is loaded from Hugging Face by name.


### Run BoSpell
1. From Python:

    ```python
    from tibetan_spellcheck import correct
    correct(["ཀ་ཁ།"])
    ```

2. From the command line: `tibetan-spellcheck input.txt -o output.txt --fix-particles`
3. As a REST API: `uvicorn tibetan_spellcheck.api:app --port 8000`

See the [reference](docs/reference.md) for every option.


### Troubleshoot BoSpell

<table>
  <tr>
   <td>
    Issue
   </td>
   <td>
    Solution
   </td>
  </tr>
  <tr>
   <td>
    "the dictionary rules need the `hunspell` program"
   </td>
   <td>
    Install hunspell (`brew install hunspell` or `apt install hunspell`) and set `TISPELL_HUNSPELL_DIC`.
   </td>
  </tr>
  <tr>
   <td>
    The model does not download
   </td>
   <td>
    Check that `HF_TOKEN` is set and has access to `BDRC/tibetan-byt5-v12b`.
   </td>
  </tr>
  <tr>
   <td>
    Correction is slow on a laptop
   </td>
   <td>
    The model runs on CPU unless CUDA is available. Use a GPU or the Modal deployment in `deploy/`.
   </td>
  </tr>
</table>


## Contributing guidelines
If you'd like to help out, check out our [contributing guidelines](/CONTRIBUTING.md).


## Additional documentation

For more information:
* [Reference](docs/reference.md): packages, command line, REST API, deployment
* [Particle rules](packages/tibetan-particles/docs/RULES.md): every rule and its table
* [Glossary](GLOSSARY.md): the terms used in this repository


## How to get help
* File an issue.
* Email us at openpecha[at]gmail.com.
* Join our [discord](https://discord.com/invite/7GFpPFSTeA).


## Terms of use
BoSpell is licensed under the [MIT License](/LICENSE).
