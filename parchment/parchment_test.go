package parchment

import (
	"bytes"
	"context"
	"encoding/json"
	"testing"
	"time"

	"github.com/rs/zerolog"
	"github.com/stretchr/testify/assert"
)

func TestNewLoggerInContext(t *testing.T) {
	ctx := context.Background()
	ctx = New(ctx)

	logger := FromContext(ctx)
	assert.NotEqual(t, zerolog.Nop(), logger, "logger should not be a no-op logger")
}

func TestLoggerNotInContext(t *testing.T) {
	ctx := context.Background()
	logger := FromContext(ctx)

	assert.Equal(t, zerolog.Nop(), logger, "logger should be a no-op logger when not set in context")
}

// TestAddToLogger test adding fields to logger
func TestAddToLogger(t *testing.T) {
	// Create a buffer to capture log output
	var buf bytes.Buffer
	logger := zerolog.New(&buf).With().Timestamp().Logger()

	// Store logger in context
	ctx := context.WithValue(context.Background(), Key, logger)

	// Define structured fields
	fields := []LoggerField{
		{Key: "string_key", Value: "string_value"},
		{Key: "int_key", Value: 42},
		{Key: "float_key", Value: 3.14},
		{Key: "bool_key", Value: true},
	}

	// Add fields to logger
	ctx = AddToLogger(ctx, fields)
	logger = FromContext(ctx)

	// Log an event to capture the output
	logger.Info().Msg("test log")

	// Parse the log output
	var logData map[string]any
	err := json.Unmarshal(buf.Bytes(), &logData)
	assert.NoError(t, err, "Failed to parse log output")

	// Validate that each field is correctly added
	assert.Equal(t, "string_value", logData["string_key"])
	assert.Equal(t, float64(42), logData["int_key"]) // JSON numbers are float64
	assert.Equal(t, 3.14, logData["float_key"])
	assert.Equal(t, true, logData["bool_key"])
}

// TestLoggerPreservesExistingFields test adding fields are preserved over time
func TestLoggerPreservesExistingFields(t *testing.T) {
	ctx := New(context.Background())

	// Add first set of fields
	ctx = AddToLogger(ctx, []LoggerField{
		{Key: "first_key", Value: "first_value"},
	})

	// Add another set of fields
	ctx = AddToLogger(ctx, []LoggerField{
		{Key: "second_key", Value: "second_value"},
	})

	logger := FromContext(ctx)

	// Capture log output
	var buf bytes.Buffer
	logger = logger.Output(&buf)

	logger.Info().Msg("test log")

	var logData map[string]interface{}
	err := json.Unmarshal(buf.Bytes(), &logData)
	assert.NoError(t, err, "Failed to parse log output")

	// Ensure both fields exist
	assert.Equal(t, "first_value", logData["first_key"])
	assert.Equal(t, "second_value", logData["second_key"])
}

// TestLoggerContextKeyRemainsSame test that the logger is in the same key
func TestLoggerContextKeyRemainsSame(t *testing.T) {
	ctx := New(context.Background())
	_, exists := ctx.Value(Key).(zerolog.Logger)

	assert.True(t, exists, "Logger should be stored in context with the correct key")
}

// TestMultipleNewCalls should preserve logger across New calls
func TestMultipleNewCalls(t *testing.T) {
	ctx := New(context.Background())

	// Add a field
	ctx = AddToLogger(ctx, []LoggerField{{Key: "existing", Value: "value"}})

	// Call New again
	ctx = New(ctx)

	logger := FromContext(ctx)

	// Capture log output
	var buf bytes.Buffer
	logger = logger.Output(&buf)

	logger.Info().Msg("test log")

	var logData map[string]any
	err := json.Unmarshal(buf.Bytes(), &logData)
	assert.NoError(t, err, "Failed to parse log output")

	// Ensure field still exists
	assert.Nil(t, logData["existing"], "Calling New should reset fields")
}

func TestLoggerHandlesUnsupportedTypesGracefully(t *testing.T) {
	type customStruct struct {
		Name string
		Age  int
	}

	ctx := New(context.Background())

	customValue := customStruct{Name: "Nakul", Age: 18}
	ctx = AddToLogger(ctx, []LoggerField{{Key: "custom_struct", Value: customValue}})

	logger := FromContext(ctx)

	// Capture log output
	var buf bytes.Buffer
	logger = logger.Output(&buf)

	logger.Info().Msg("test log")

	var logData map[string]interface{}
	err := json.Unmarshal(buf.Bytes(), &logData)
	assert.NoError(t, err, "Failed to parse log output")

	// Ensure it was converted to string
	assert.Equal(t, "{Nakul 18}", logData["custom_struct"])
}

func TestDerivedContextPreservesKeysAndDeadline(t *testing.T) {
	deadline := time.Now().Add(5 * time.Minute)
	parentCtx, cancel := context.WithDeadline(context.Background(), deadline)
	defer cancel()

	parentCtx = New(parentCtx)
	parentCtx = AddToLogger(parentCtx, []LoggerField{
		{Key: "parent_key", Value: "parent_value"},
	})

	parentDeadline, parentDeadlineExists := parentCtx.Deadline()
	assert.True(t, parentDeadlineExists, "Parent context should have a deadline")

	childCtx, childCancel := context.WithDeadline(parentCtx, parentDeadline)
	defer childCancel()
	childCtx = AddToLogger(childCtx, []LoggerField{
		{Key: "child_key", Value: "child_value"},
	})

	childDeadline, childDeadlineExists := childCtx.Deadline()
	assert.True(t, childDeadlineExists, "Child context should have a deadline")
	assert.Equal(t, parentDeadline, childDeadline, "Deadline should remain the same in derived context")

	// Ensure parent key is in child context
	var parentBuf bytes.Buffer
	parentLogger := FromContext(parentCtx).Output(&parentBuf)
	parentLogger.Info().Msg("test parent log")

	var childBuf bytes.Buffer
	childLogger := FromContext(childCtx).Output(&childBuf)
	childLogger.Info().Msg("test child log")

	// Parse logs
	var parentLogData, childLogData map[string]any
	err1 := json.Unmarshal(parentBuf.Bytes(), &parentLogData)
	err2 := json.Unmarshal(childBuf.Bytes(), &childLogData)
	assert.NoError(t, err1, "Failed to parse parent log output")
	assert.NoError(t, err2, "Failed to parse child log output")

	// Validate parent log contains only parent fields
	assert.Equal(t, "parent_value", parentLogData["parent_key"])
	_, parentHasChildKey := parentLogData["child_key"]
	assert.False(t, parentHasChildKey, "Parent log should not contain child key")

	// Validate child log contains both parent and child fields
	assert.Equal(t, "parent_value", childLogData["parent_key"])
	assert.Equal(t, "child_value", childLogData["child_key"])
}
