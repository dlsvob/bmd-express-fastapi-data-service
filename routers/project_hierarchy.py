"""
Project Hierarchy Router

Provides endpoints for retrieving hierarchical views of BMD Express data.
Returns tree structures of projects, analysis results, experiments, etc.
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import List, Dict, Any, Optional
from services.db_service import DatabaseService, db_service

router = APIRouter(prefix="/hierarchy", tags=["Project Hierarchy"])


@router.get("/project-tree")
def get_project_tree(
    db: DatabaseService = Depends(lambda: db_service)
):
    """
    Get complete project hierarchy tree.

    Returns hierarchical structure:
    - datasets (projects)
      - categoryAnalysisResultsSets
        - bmdResults
        - doseResponseExperiments
        - prefilterResultSets

    Example:
        GET /hierarchy/project-tree

    Returns:
        [
          {
            "name": "Project Name",
            "analysisSets": [
              {
                "name": "Analysis Set Name",
                "bmdResult": "BMD Result Name",
                "experiment": "Experiment Name",
                "prefilter": "Prefilter Name"
              }
            ]
          }
        ]
    """
    # Check database connection
    if not db.conn:
        raise HTTPException(400, "No database connection. Connect to a project or PIN first.")

    try:
        # Get all datasets (projects)
        datasets = db.conn.execute("SELECT id, name FROM datasets ORDER BY id").fetchall()

        projects = []

        for dataset_row in datasets:
            dataset_id = dataset_row[0]
            dataset_name = dataset_row[1]

            # Get all category analysis results sets for this dataset
            analysis_sets_query = """
                SELECT id, name, bmdResultId
                FROM categoryAnalysisResultsSets
                WHERE datasetId = ?
                ORDER BY id
            """
            analysis_sets = db.conn.execute(analysis_sets_query, [dataset_id]).fetchall()

            analysis_sets_list = []

            for set_row in analysis_sets:
                set_id = set_row[0]
                set_name = set_row[1]
                bmd_result_id = set_row[2]

                # Get bmdResult info
                bmd_query = """
                    SELECT name, doseResponseExperimentId, prefilterResultSetId
                    FROM bmdResults
                    WHERE id = ?
                """
                bmd_result = db.conn.execute(bmd_query, [bmd_result_id]).fetchone()

                bmd_name = None
                experiment_name = None
                prefilter_name = None

                if bmd_result:
                    bmd_name = bmd_result[0]
                    experiment_id = bmd_result[1]
                    prefilter_id = bmd_result[2]

                    # Get experiment name
                    if experiment_id:
                        exp_result = db.conn.execute(
                            "SELECT name FROM doseResponseExperiments WHERE id = ?",
                            [experiment_id]
                        ).fetchone()
                        if exp_result:
                            experiment_name = exp_result[0]

                    # Get prefilter name
                    if prefilter_id:
                        prefilter_result = db.conn.execute(
                            "SELECT name FROM prefilterResultSets WHERE id = ?",
                            [prefilter_id]
                        ).fetchone()
                        if prefilter_result:
                            prefilter_name = prefilter_result[0]

                analysis_sets_list.append({
                    "name": set_name,
                    "bmdResult": bmd_name,
                    "experiment": experiment_name,
                    "prefilter": prefilter_name
                })

            projects.append({
                "name": dataset_name,
                "analysisSets": analysis_sets_list
            })

        return projects

    except Exception as e:
        raise HTTPException(500, f"Failed to build project tree: {str(e)}")
