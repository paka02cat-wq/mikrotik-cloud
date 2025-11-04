output "service_name" { value = aws_ecs_service.svc.name }
output "task_definition_arn" { value = aws_ecs_task_definition.task.arn }
output "service_security_group_id" { value = aws_security_group.service.id }
