package main

import (
	"slices"
	"testing"
)

func checkTrace(t *testing.T, samples []Sample, want []Event) {
	t.Helper()
	got := convertToTrace(samples)
	if !slices.Equal(got, want) {
		t.Errorf("convertToTrace() =\n  %v\nwant\n  %v", got, want)
	}
}

// Run one at a time, e.g.: go test -run '^TestConvertToTrace_NoSamples$'
// Or all of them: go test -run 'TestConvertToTrace_'

func TestConvertToTrace_NoSamples(t *testing.T) {
	checkTrace(t, nil, nil)
}

func TestConvertToTrace_SingleSampleStartsEveryFrame(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 7.5, stack: []string{"main", "my_outer_function", "my_inner_function"}},
		},
		[]Event{
			{EventKindStart, 7.5, "main"},
			{EventKindStart, 7.5, "my_outer_function"},
			{EventKindStart, 7.5, "my_inner_function"},
		},
	)
}

func TestConvertToTrace_IdenticalConsecutiveStacksEmitNothing(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 1, stack: []string{"main", "f"}},
			{ts: 2, stack: []string{"main", "f"}},
			{ts: 3, stack: []string{"main", "f"}},
		},
		[]Event{
			{EventKindStart, 1, "main"},
			{EventKindStart, 1, "f"},
		},
	)
}

func TestConvertToTrace_CallThenReturn(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 7.5, stack: []string{"main"}},
			{ts: 9.2, stack: []string{"main", "my_fn"}},
			{ts: 10.7, stack: []string{"main"}},
		},
		[]Event{
			{EventKindStart, 7.5, "main"},
			{EventKindStart, 9.2, "my_fn"},
			{EventKindEnd, 10.7, "my_fn"},
		},
	)
}

func TestConvertToTrace_SiblingReplacesSibling(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 1, stack: []string{"main", "a"}},
			{ts: 2, stack: []string{"main", "b"}},
		},
		[]Event{
			{EventKindStart, 1, "main"},
			{EventKindStart, 1, "a"},
			{EventKindEnd, 2, "a"},
			{EventKindStart, 2, "b"},
		},
	)
}

func TestConvertToTrace_DeepUnwindEndsInnermostFirst(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 1, stack: []string{"main", "a", "b"}},
			{ts: 2, stack: []string{"main"}},
		},
		[]Event{
			{EventKindStart, 1, "main"},
			{EventKindStart, 1, "a"},
			{EventKindStart, 1, "b"},
			{EventKindEnd, 2, "b"},
			{EventKindEnd, 2, "a"},
		},
	)
}

func TestConvertToTrace_EmptyStackEndsEverything(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 1, stack: []string{"main", "f"}},
			{ts: 2, stack: nil},
		},
		[]Event{
			{EventKindStart, 1, "main"},
			{EventKindStart, 1, "f"},
			{EventKindEnd, 2, "f"},
			{EventKindEnd, 2, "main"},
		},
	)
}

func TestConvertToTrace_RecursionSameNameIsDistinctFrame(t *testing.T) {
	checkTrace(t,
		[]Sample{
			{ts: 1, stack: []string{"f"}},
			{ts: 2, stack: []string{"f", "f"}},
			{ts: 3, stack: []string{"f"}},
		},
		[]Event{
			{EventKindStart, 1, "f"},
			{EventKindStart, 2, "f"},
			{EventKindEnd, 3, "f"},
		},
	)
}
