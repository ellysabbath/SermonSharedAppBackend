# sermons/models.py
from django.db import models
from django.utils import timezone
from accounts.models import User

# ========== Sermon Model ==========
class Sermon(models.Model):
    """
    Sermon model - Fully public access
    Anyone can view and interact with sermons
    """
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        ACTIVE = 'active', 'Active'
        ARCHIVED = 'archived', 'Archived'
    
    class QuestionType(models.TextChoices):
        BOOLEAN = 'boolean', 'True/False'
        CHECKBOX = 'checkbox', 'Checkbox'
        SHORT_DECLARATION = 'short-declaration', 'Short Declaration'
        COMMENT = 'comment', 'Comment'
    
    # Basic Information
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, help_text="Brief description of the sermon")
    content = models.TextField(help_text="Full sermon content")
    
    # Author - No role restrictions
    author = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='sermons_created'
    )
    
    # Statistics
    views = models.PositiveIntegerField(default=0)
    responses_count = models.PositiveIntegerField(default=0, help_text="Number of responses received")
    
    # Status and visibility
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_public = models.BooleanField(default=True, help_text="Public sermons are visible to everyone")
    published_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    tags = models.JSONField(default=list, blank=True, help_text="List of tags")
    cover_image = models.ImageField(upload_to='sermon_covers/', null=True, blank=True)
    
    # Questions array - stored as JSON
    questions = models.JSONField(
        default=list, 
        blank=True,
        help_text="List of questions with type, text, and required status"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['author', 'status']),
        ]
        
    def __str__(self):
        return f"{self.title} by {self.author.name}"
    
    def save(self, *args, **kwargs):
        """Override save to handle status and published_at"""
        if self.status == self.Status.ACTIVE and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)
    
    def publish(self):
        """Publish the sermon"""
        self.status = self.Status.ACTIVE
        self.published_at = timezone.now()
        self.save()
    
    def archive(self):
        """Archive the sermon"""
        self.status = self.Status.ARCHIVED
        self.save()
    
    def increment_views(self):
        """Increment view count"""
        self.views += 1
        self.save(update_fields=['views'])
    
    def update_response_count(self):
        """Update response count based on related responses"""
        self.responses_count = SermonResponse.objects.filter(sermon=self).count()
        self.save(update_fields=['responses_count'])
    
    def get_questions(self):
        """Get questions in a structured format"""
        return self.questions
    
    def add_question(self, question_data):
        """
        Add a question to the sermon
        question_data: {
            'type': 'boolean'|'checkbox'|'short-declaration'|'comment',
            'text': str,
            'required': bool,
            'options': list (optional for checkbox)
        }
        """
        if not isinstance(self.questions, list):
            self.questions = []
        
        import uuid
        question_data['id'] = str(uuid.uuid4())
        
        self.questions.append(question_data)
        self.save(update_fields=['questions'])
        return question_data
    
    def remove_question(self, question_id):
        """Remove a question by ID"""
        self.questions = [q for q in self.questions if q.get('id') != question_id]
        self.save(update_fields=['questions'])
    
    def update_question(self, question_id, updated_data):
        """Update a specific question"""
        for i, q in enumerate(self.questions):
            if q.get('id') == question_id:
                self.questions[i].update(updated_data)
                self.save(update_fields=['questions'])
                return self.questions[i]
        return None
    
    @property
    def is_draft(self):
        return self.status == self.Status.DRAFT
    
    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE
    
    @property
    def is_archived(self):
        return self.status == self.Status.ARCHIVED


# ========== Sermon Response Model ==========
class SermonResponse(models.Model):
    """
    Responses to sermon questions - Public access
    """
    sermon = models.ForeignKey(
        Sermon, 
        on_delete=models.CASCADE,
        related_name='sermon_responses'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='user_sermon_responses',
        null=True,
        blank=True,
        help_text="User can be null for anonymous responses"
    )
    
    # Optional name/email for anonymous responses
    respondent_name = models.CharField(max_length=255, blank=True, help_text="Name for anonymous responses")
    respondent_email = models.EmailField(blank=True, help_text="Email for anonymous responses")
    
    # Store responses as JSON
    answers = models.JSONField(
        default=list,
        help_text="List of answers to sermon questions"
    )
    
    # Approval status - Optional, can be auto-approved
    is_approved = models.BooleanField(default=True, help_text="Auto-approve for public access")
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_sermon_responses'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    
    # Engagement
    likes = models.PositiveIntegerField(default=0)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        # Remove unique_together to allow multiple responses
        
    def __str__(self):
        if self.user:
            return f"Response to {self.sermon.title} by {self.user.name}"
        return f"Response to {self.sermon.title} by {self.respondent_name or 'Anonymous'}"
    
    def approve(self, approver=None):
        """Approve this response"""
        self.is_approved = True
        self.approved_by = approver
        self.approved_at = timezone.now()
        self.save()
        self.sermon.update_response_count()
    
    def like(self):
        """Increment likes"""
        self.likes += 1
        self.save(update_fields=['likes'])
    
    def get_answer_for_question(self, question_id):
        """Get answer for a specific question"""
        for answer in self.answers:
            if answer.get('questionId') == question_id:
                return answer.get('value')
        return None


# ========== Sermon View Model ==========
class SermonView(models.Model):
    """
    Track sermon views - Public tracking
    """
    sermon = models.ForeignKey(
        Sermon,
        on_delete=models.CASCADE,
        related_name='view_records'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='sermon_views'
    )
    session_key = models.CharField(max_length=255, blank=True, null=True, help_text="For anonymous tracking")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    viewed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-viewed_at']
        
    def __str__(self):
        return f"View of {self.sermon.title} at {self.viewed_at}"


# ========== Engagement Metric Model ==========
class EngagementMetric(models.Model):
    """
    Track engagement metrics over time - Public analytics
    """
    date = models.DateField()
    
    # Metrics
    total_responses = models.PositiveIntegerField(default=0)
    total_sermons = models.PositiveIntegerField(default=0)
    total_views = models.PositiveIntegerField(default=0)
    unique_visitors = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['-date']
        unique_together = ['date']
        
    def __str__(self):
        return f"Engagement for {self.date}"


# ========== Dashboard Stats Model ==========
class DashboardStats(models.Model):
    """
    Cache dashboard statistics for quick access - Public stats
    """
    # Overview stats
    total_sermons = models.PositiveIntegerField(default=0)
    total_responses = models.PositiveIntegerField(default=0)
    total_views = models.PositiveIntegerField(default=0)
    
    # Timestamps
    calculated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = 'Dashboard Stats'
        
    def __str__(self):
        return f"Dashboard Stats - {self.calculated_at}"
    
    @classmethod
    def refresh_stats(cls):
        """Recalculate and update dashboard stats"""
        from django.db.models import Sum
        
        stats = cls.objects.first()
        if not stats:
            stats = cls()
        
        stats.total_sermons = Sermon.objects.filter(status=Sermon.Status.ACTIVE).count()
        stats.total_responses = SermonResponse.objects.count()
        stats.total_views = Sermon.objects.aggregate(total=Sum('views'))['total'] or 0
        
        stats.save()
        return stats


# ========== Notification Model ==========
class Notification(models.Model):
    """
    User notifications - Public notifications
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    email = models.EmailField(blank=True, help_text="For non-registered users")
    
    # Notification content
    title = models.CharField(max_length=255)
    message = models.TextField()
    
    # Type and link
    notification_type = models.CharField(max_length=50, default='general')
    related_object_id = models.PositiveIntegerField(null=True, blank=True)
    deep_link = models.CharField(max_length=255, blank=True)
    
    # Status
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return self.title
    
    def mark_as_read(self):
        """Mark notification as read"""
        self.is_read = True
        self.read_at = timezone.now()
        self.save()