// SPDX-License-Identifier: AGPL-3.0-or-later
// Minimal stand-in so that kin_d5x.c (AP9) builds without Kalico.
#pragma once
#define __visible __attribute__((externally_visible)) __declspec(dllexport)
#ifndef _WIN32
#undef __visible
#define __visible __attribute__((visibility("default")))
#endif
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))
