package intervals

import "sort"

func sortIntervals(intervals [][]int) [][]int {

	res := make([][]int, len(intervals))
	copy(res, intervals)

	sort.Slice(res, func(i, j int) bool {
		return res[i][0] < res[j][0]
	})

	return res

}
