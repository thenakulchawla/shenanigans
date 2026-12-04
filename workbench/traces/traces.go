package main

// Problem: Converting stack samples to a trace

// Sampling profilers are a performance analysis tool for finding the slow parts
// of your code by periodically sampling the entire call stack (lots of code
// might run between samples). In our problem the samples will be a list of
// Samples of a float timestamp and a list of function names, in order by
// timestamp, like this:

type Sample struct {
	ts    float64
	stack []string
}

// Sometimes it's nice to visualize these samples on a chronological timeline of
// the call stack using a trace visualizer UI. To do this we need to convert
// the samples into a list of start and end events for each function call. The
// events should be in a list order such that a nested function call's end event
// is before the enclosing call's end event. Assume call frames in the last
// sample haven't finished. The resulting events should use the Event type:

type EventKind string

const (
	EventKindStart EventKind = "start"
	EventKindEnd   EventKind = "end"
)

type Event struct {
	kind EventKind
	ts   float64
	name string
}

func convertToTrace(samples []Sample) []Event {

	var events []Event
	if len(samples) == 0 {
		return events
	}

	var prev []string
	for _, s := range samples {

		// common prefix
		k := 0
		for k < len(prev) && k < len(s.stack) && prev[k] == s.stack[k] {
			k++
		}

		for i := len(prev) - 1; i >= k; i-- {
			events = append(events, Event{EventKindEnd, s.ts, prev[i]})
		}

		for i := k; i < len(s.stack); i++ {
			events = append(events, Event{EventKindStart, s.ts, s.stack[i]})
		}

		prev = s.stack
	}

	return events
}
