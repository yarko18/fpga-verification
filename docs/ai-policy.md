# Artificial intelligence and text/data mining policy

Copyright 2026 Yaroslav Mariukha.

This policy summarizes Section 8.1 of the FPGA Verification Commercial
Reciprocity License 2.1. The complete LICENSE controls.

## Permitted

- AI-assisted discovery, indexing, reading and analysis of public source
  code, documentation, tests, repository history and Public API, including
  explanations, debugging and assistance with permitted modifications.
- Local and hosted coding assistants, search, RAG and internal knowledge
  indexes, including embeddings, for inference and retrieval only.
- AI training, including commercial model training, on independent caller-side
  examples and official examples demonstrating use of the documented Public
  API, with the API contracts necessary to understand those examples.
  The examples must not contain or reveal the internal implementation.

## Not permitted

- Inclusion of implementation code, internal tests, private interfaces,
  implementation-revealing documentation, prompts, outputs, summaries or
  derived representations in AI training or model-development datasets.
- Pretraining, fine-tuning, distillation, reinforcement learning or other
  model improvement on non-exempt licensed materials.
- Repurposing inference-only indexes or supplying non-exempt materials to
  third parties for training, including through synthetic or transformed data.
- Treating the Public API usage exception as permission to train on the
  entire documentation or repository.

When using hosted AI services, use terms and settings that exclude non-exempt
materials and implementation-revealing inputs and outputs from training and
model-development reuse. Retention and indexing for inference alone are
permitted; do not submit non-exempt materials when training exclusion cannot
be ensured.

These permissions do not independently authorize commercial project use
of the Software, distribution of modifications or prohibited territorial
connections. The Public API usage training exception does not require a
commercial-use agreement solely for processing eligible examples for training;
commercial execution or use of the Software itself still requires prior
written agreement except for the limited evaluation in Section 3.5. Independent third-party rights are unaffected.

## Rights reservation

Text and data mining rights are expressly reserved outside the permissions
in Section 8.1, to the maximum extent permitted by applicable law, including
Article 4(3) of Directive (EU) 2019/790. Public access is not permission to
train on the implementation.

Contact: yarko@proton.me

Full terms: [LICENSE on GitHub](https://github.com/yarko18/fpga-verification/blob/main/LICENSE).
